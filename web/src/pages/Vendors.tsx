// The firm's vendors (docs/specs/m3-3-vendor-page.md): every vendor of the
// company by name, with what its associations were billed by it, have paid
// and still owe. The page reads and changes nothing.
//
// Since docs/specs/v2-vendor-records.md each vendor is shown with its
// standing on a day: the day the address names, or the reader's own, which
// `web/src/today.ts` gives. The page reads no clock, and the words and the
// colour of a standing are those of `web/src/states.ts`.
//
// Since docs/specs/v3-insurance-required.md the card of what insurance the
// vendors must carry stands above the table and asks for itself.
import { useInfiniteQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { formatCents } from "../money";
import { pillClass, standingState, UNPAID, VENDOR } from "../states";
import { dayAsked, isDay } from "../today";
import { InsuranceRequired } from "./InsuranceRequired";

type VendorItem = components["schemas"]["VendorListOut"];

const PAGE_SIZE = 50;

/** The longest text the search takes, which is the server's limit. */
export const MAX_SEARCH_LENGTH = 100;

// The three trades whose word is not the stored one with a capital first
// letter.
const TRADE_TEXT: Record<string, string> = {
  hvac: "HVAC",
  pest_control: "Pest control",
  tree_service: "Tree service",
  general_handyman: "General handyman",
};

/** A trade in words: `pool` is "Pool" and `pest_control` "Pest control". */
export function tradeText(trade: string): string {
  return (
    TRADE_TEXT[trade] ?? `${trade.slice(0, 1).toUpperCase()}${trade.slice(1)}`
  );
}

/** What `show` holds in an address that asks for the vendors that need
 * attention. */
const ATTENTION = "attention";

/** The first and the last day a day's field takes: the days a text of four
 * digits of a year can name. */
export const FIRST_DAY = "0001-01-01";
export const LAST_DAY = "9999-12-31";

/** The `on` of an address when it is a day; null when the address has
 * none, or one that is no day, which is ignored. */
export function onOf(searchParams: URLSearchParams): string | null {
  const on = searchParams.get("on");
  return on !== null && isDay(on) ? on : null;
}

/**
 * The search an address asks for: its `q` with its ends trimmed, and no
 * longer than the field takes. Spaces only is no search.
 */
export function askedSearch(q: string | null): string {
  return (q ?? "").trim().slice(0, MAX_SEARCH_LENGTH).trim();
}

type SearchBoxProps = {
  /** The text the address holds, which the field starts with. */
  asked: string;
  onSearch: (text: string) => void;
};

function SearchBox({ asked, onSearch }: SearchBoxProps) {
  const [text, setText] = useState(asked);

  function submit(event: FormEvent) {
    event.preventDefault();
    onSearch(text.trim());
  }

  return (
    <form className="vendor-search" onSubmit={submit}>
      <label>
        Search vendors
        <input
          type="search"
          value={text}
          maxLength={MAX_SEARCH_LENGTH}
          onChange={(event) => setText(event.target.value)}
        />
      </label>
      <button type="submit">Search</button>
    </form>
  );
}

type VendorRowProps = {
  vendor: VendorItem;
  /** The day the address names, which the name's link carries; null when
   * it names none. */
  on: string | null;
};

function VendorRow({ vendor, on }: VendorRowProps) {
  // The state of a standing that is not good; none for a vendor in good
  // standing and for an answer with no standing.
  const mark = standingState(vendor.standing);
  return (
    <tr>
      <td>
        <Link
          className="row-link"
          to={
            on === null
              ? `/vendors/${vendor.id}`
              : `/vendors/${vendor.id}?on=${on}`
          }
        >
          {vendor.name}
        </Link>
      </td>
      <td>{tradeText(vendor.trade)}</td>
      {/* A vendor that is active and in good standing has an empty cell. */}
      <td>
        {!vendor.is_active && (
          <span className={pillClass(VENDOR.inactive)}>
            {VENDOR.inactive.text}
          </span>
        )}
        {!vendor.is_active && mark !== null && " "}
        {mark !== null && <span className={pillClass(mark)}>{mark.text}</span>}
      </td>
      <td className="number">{vendor.bill_count}</td>
      <td className="number">{formatCents(vendor.billed_cents)}</td>
      <td className="number">{formatCents(vendor.paid_cents)}</td>
      <td className="number">{formatCents(vendor.waiting_cents)}</td>
    </tr>
  );
}

export function Vendors() {
  const [searchParams, setSearchParams] = useSearchParams();
  const asked = askedSearch(searchParams.get("q"));
  // The day the address names, and the day the list is asked with: that
  // one, or the reader's own.
  const onInAddress = onOf(searchParams);
  const on = dayAsked(searchParams);
  const attention = searchParams.get("show") === ATTENTION;

  const vendors = useInfiniteQuery({
    // The search, the day and the choice are part of the key, so another
    // of any of them fetches afresh.
    queryKey: ["vendors", asked, on, attention],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) => {
      const { data, response } = await api.GET("/api/vendors", {
        params: {
          query: {
            // An empty search is left out of the request.
            q: asked === "" ? undefined : asked,
            limit: PAGE_SIZE,
            cursor: pageParam,
            // The day is always sent; the choice only when it is made.
            on,
            attention: attention ? true : undefined,
          },
        },
      });
      if (!data) {
        throw new Error(`GET /api/vendors answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  /** The address with a search, a choice and a day: each is left out
   * where there is none, and the three stand in this order. */
  function goTo(q: string, show: boolean, day: string | null) {
    const next: Record<string, string> = {};
    if (q !== "") {
      next.q = q;
    }
    if (show) {
      next.show = ATTENTION;
    }
    if (day !== null) {
      next.on = day;
    }
    setSearchParams(next);
  }

  /** Put the search in the address, or take it out. The choice and the
   * day are kept. */
  function search(text: string) {
    goTo(text, attention, onInAddress);
  }

  /** Put a day in the address. An empty field takes it out, which is
   * today; a text that is no day changes nothing. */
  function asOf(text: string) {
    if (text === "") {
      goTo(asked, attention, null);
    } else if (isDay(text)) {
      goTo(asked, attention, text);
    }
  }

  return (
    <section>
      <h1>Vendors</h1>
      {/* Made anew when the address asks for another search, so that the
          field always starts with what the address holds. */}
      <SearchBox key={asked} asked={asked} onSearch={search} />
      <div className="filters">
        <label>
          Show
          <select
            className="vendor-field"
            value={attention ? ATTENTION : ""}
            onChange={(event) =>
              goTo(asked, event.target.value === ATTENTION, onInAddress)
            }
          >
            <option value="">All vendors</option>
            <option value={ATTENTION}>Needs attention</option>
          </select>
        </label>
        <label>
          As of
          <input
            className="vendor-field"
            type="date"
            value={on}
            min={FIRST_DAY}
            max={LAST_DAY}
            onChange={(event) => asOf(event.target.value)}
          />
        </label>
      </div>
      <InsuranceRequired />
      {content()}
    </section>
  );

  function content() {
    if (vendors.isPending) {
      return <p className="status">Loading vendors…</p>;
    }
    if (vendors.isError) {
      return (
        <p className="error" role="alert">
          Could not load the vendors.{" "}
          <button type="button" onClick={() => vendors.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const rows = vendors.data.pages.flatMap((page) => page.items);
    if (rows.length === 0) {
      return <p className="status">{nothingToShow()}</p>;
    }
    return (
      <>
        <div className="table-card">
          <table className="vendors">
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Trade</th>
                <th scope="col">Standing</th>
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
              </tr>
            </thead>
            <tbody>
              {rows.map((vendor) => (
                <VendorRow key={vendor.id} vendor={vendor} on={onInAddress} />
              ))}
            </tbody>
          </table>
        </div>
        {vendors.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={vendors.isFetchingNextPage}
            onClick={() => vendors.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }

  /** What the page says when it has no vendor to list. */
  function nothingToShow(): string {
    if (asked !== "") {
      return "No vendor matches.";
    }
    return attention ? "No vendor needs attention." : "No vendors yet.";
  }
}

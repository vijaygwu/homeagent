// The firm's vendors (docs/specs/m3-3-vendor-page.md): every vendor of the
// company by name, with what its associations were billed by it, have paid
// and still owe. The page reads and changes nothing.
import { useInfiniteQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { formatCents } from "../money";
import { pillClass, UNPAID, VENDOR } from "../states";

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

/** Whether a vendor is active, in a word: the one table's. */
export function activeText(isActive: boolean): string {
  return (isActive ? VENDOR.active : VENDOR.inactive).text;
}

/** The colour of the pill that word is shown in: the one table's. */
export function activePill(isActive: boolean): string {
  return pillClass(isActive ? VENDOR.active : VENDOR.inactive);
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

function VendorRow({ vendor }: { vendor: VendorItem }) {
  return (
    <tr>
      <td>
        <Link className="row-link" to={`/vendors/${vendor.id}`}>
          {vendor.name}
        </Link>
      </td>
      <td>{tradeText(vendor.trade)}</td>
      <td>
        <span className={activePill(vendor.is_active)}>
          {activeText(vendor.is_active)}
        </span>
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

  const vendors = useInfiniteQuery({
    // The search is part of the key, so another search fetches afresh.
    queryKey: ["vendors", asked],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) => {
      const { data, response } = await api.GET("/api/vendors", {
        params: {
          query: {
            // An empty search is left out of the request.
            q: asked === "" ? undefined : asked,
            limit: PAGE_SIZE,
            cursor: pageParam,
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

  /** Put the search in the address, or take it out. */
  function search(text: string) {
    setSearchParams(text === "" ? {} : { q: text });
  }

  return (
    <section>
      <h1>Vendors</h1>
      {/* Made anew when the address asks for another search, so that the
          field always starts with what the address holds. */}
      <SearchBox key={asked} asked={asked} onSearch={search} />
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
      return (
        <p className="status">
          {asked === "" ? "No vendors yet." : "No vendor matches."}
        </p>
      );
    }
    return (
      <>
        <div className="table-card">
          <table className="vendors">
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Trade</th>
                <th scope="col">Status</th>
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
                <VendorRow key={vendor.id} vendor={vendor} />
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
}

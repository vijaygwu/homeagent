// The list of the associations (docs/specs/u1-the-association-in-view.md):
// every association of the company in one answer, with what waits there
// and how its books stand. The name is the link into an association. The
// list can be searched and sorted, and both are the browser's: the answer
// holds every association, so neither asks the server anything. The search,
// the order and the tab a person came from are kept in the address.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import {
  Link,
  useLocation,
  useNavigationType,
  useSearchParams,
} from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { useSession } from "../session";
import { SortArrow } from "../shell/marks";
import { TABS } from "../shell/Shell";
import { ASSOCIATION_KIND, BOOKS, pillClass, pillOf } from "../states";
import { ADD_AN_ASSOCIATION, AddAssociation } from "./AddAssociation";
import { useDocumentEntry } from "./add-document/entry";
import { amountText, monthInWords } from "./packetText";

type Row = components["schemas"]["AssociationListItemOut"];
type Direction = "asc" | "desc";

/**
 * A column of the list: the name its order has in the address, its
 * heading, the direction its first press sorts in, and what a row is
 * sorted by under it, which is null for a row that has no value there.
 */
type Column = {
  sort: string;
  label: string;
  first: Direction;
  /** Whether its cells hold a number, set at the right. */
  number: boolean;
  value: (row: Row) => string | number | null;
};

// The eight columns, in their order. Text is sorted A to Z first, a month
// oldest first, and a number largest first. A closed month is sorted as
// the server writes it, `2025-02`, and so by the month and not by its
// words.
const COLUMNS: Column[] = [
  // The server's order is by name: `sorted` keeps it, or turns it round,
  // and compares no name itself.
  {
    sort: "name",
    label: "Name",
    first: "asc",
    number: false,
    value: (row) => row.name,
  },
  {
    sort: "kind",
    label: "Kind",
    first: "asc",
    number: false,
    value: (row) => row.kind,
  },
  {
    sort: "state",
    label: "State",
    first: "asc",
    number: false,
    value: (row) => row.state,
  },
  {
    sort: "units",
    label: "Units",
    first: "desc",
    number: true,
    value: (row) => row.unit_count,
  },
  {
    sort: "waiting",
    label: "Waiting",
    first: "desc",
    number: true,
    value: (row) => row.waiting,
  },
  {
    sort: "closed",
    label: "Closed through",
    first: "asc",
    number: false,
    value: (row) => row.closed_through,
  },
  {
    sort: "operating",
    label: "Operating cash",
    first: "desc",
    number: true,
    value: (row) => row.operating_cash_cents,
  },
  {
    sort: "reserve",
    label: "Reserve cash",
    first: "desc",
    number: true,
    value: (row) => row.reserve_cash_cents,
  },
];

// At rest the rows stand in the server's order, which is Name, A to Z.
const NAME = COLUMNS[0] as Column;

/** The longest text the search field takes. */
const SEARCH_LENGTH = 100;

/**
 * The rows in the order of a column. Rows with equal values keep the
 * server's order, and a row with no value in the column comes last in both
 * directions.
 */
function sorted(rows: Row[], column: Column, direction: Direction): Row[] {
  if (column === NAME) {
    return direction === "asc" ? rows : [...rows].reverse();
  }
  const sign = direction === "asc" ? 1 : -1;
  return [...rows].sort((left, right) => {
    const [first, second] = [column.value(left), column.value(right)];
    if (first === null || second === null) {
      return first === second ? 0 : first === null ? 1 : -1;
    }
    return first < second ? -sign : first > second ? sign : 0;
  });
}

/** The rows whose name holds the text as one piece, in any letter case.
 * The text's ends are trimmed for the comparison alone. */
function matching(rows: Row[], text: string): Row[] {
  const sought = text.trim().toLowerCase();
  return rows.filter((row) => row.name.toLowerCase().includes(sought));
}

/** A cash figure: a zero is written out, and no figure is an empty cell. */
function cashText(cents: number | null): string {
  return cents === null ? "" : amountText(cents);
}

export function Associations() {
  const [params, setParams] = useSearchParams();
  const location = useLocation();
  const navigationType = useNavigationType();
  const { data: user } = useSession();
  // The form that adds an association, for an admin, and the one just added.
  const [adding, setAdding] = useState(false);
  const [added, setAdded] = useState<{ id: string; name: string } | null>(null);
  // What the list told of one whose result was not known.
  const [listed, setListed] = useState<string | null>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const wasAdding = useRef(false);
  useEffect(() => {
    // The keyboard's place goes back to the button once the form is gone.
    if (wasAdding.current && !adding) {
      opener.current?.focus();
    }
    wasAdding.current = adding;
  }, [adding]);

  // The tab a person came from, by the header's link: a name then leads to
  // that tab of its association. Any other `tab` is read as none.
  const tab = TABS.find((entry) => entry.segment === params.get("tab")) ?? null;

  // The order: a `sort` that is none of the eight is read as nothing, and
  // so is a `dir` with no `sort`. A `dir` that is neither of the two takes
  // the column's first direction.
  const asked = COLUMNS.find((column) => column.sort === params.get("sort"));
  const column = asked ?? NAME;
  const dir = params.get("dir");
  const direction: Direction =
    asked === undefined
      ? "asc"
      : dir === "asc" || dir === "desc"
        ? dir
        : asked.first;

  // The search. The field holds its own text, so that typing is never held
  // up by the address, which follows it. When the address changes and not
  // by this page, by a link or the browser's Back, the field follows the
  // address.
  const inAddress = params.get("q") ?? "";
  const [text, setText] = useState(inAddress);
  const [seen, setSeen] = useState(location.key);
  if (location.key !== seen) {
    setSeen(location.key);
    if (navigationType !== "REPLACE") {
      setText(inAddress);
    }
  }

  const associations = useQuery({
    queryKey: ["associations"],
    queryFn: async () => {
      const { data, response } = await api.GET("/api/work/associations");
      if (!data) {
        throw new Error(
          `GET /api/work/associations answered ${response.status}`,
        );
      }
      return data.items;
    },
  });

  // Whether this copy takes documents, which a hosted one does not. It is the
  // copy's own setting, asked through any association there is.
  const entry = useDocumentEntry(
    user?.role === "admin" && (adding || added !== null)
      ? (added?.id ?? associations.data?.[0]?.id)
      : undefined,
  );

  /** Change the address in place: the browser's Back leaves the list. */
  function inPlace(change: (address: URLSearchParams) => void) {
    setParams(
      (before) => {
        const after = new URLSearchParams(before);
        change(after);
        return after;
      },
      { replace: true },
    );
  }

  /** The search as it is typed, spaces at its ends included; an empty one
   * is left out of the address. */
  function search(typed: string) {
    setText(typed);
    inPlace((address) => {
      if (typed === "") {
        address.delete("q");
      } else {
        address.set("q", typed);
      }
    });
  }

  /** A press on a heading: the sorted one is turned round, and another is
   * sorted in its first direction. Name, A to Z, is the list at rest and
   * leaves nothing in the address. */
  function press(pressed: Column) {
    const next: Direction =
      pressed !== column ? pressed.first : direction === "asc" ? "desc" : "asc";
    inPlace((address) => {
      if (pressed === NAME && next === "asc") {
        address.delete("sort");
        address.delete("dir");
      } else {
        address.set("sort", pressed.sort);
        address.set("dir", next);
      }
    });
  }

  return (
    <section className="associations-page">
      <h1>Associations</h1>
      {add()}
      {content()}
    </section>
  );

  /** Reads the list again, and gives its names, or null where it could not be
   * read. */
  async function readList(): Promise<string[] | null> {
    const read = await associations.refetch();
    return read.isError ? null : (read.data?.map((one) => one.name) ?? null);
  }

  /** The button, the form in its place, and what was just added. */
  function add() {
    if (user?.role !== "admin") {
      return null;
    }
    if (adding) {
      return (
        <AddAssociation
          user={user}
          shared={entry.data?.open === false}
          onReadList={readList}
          onAdded={(one) => {
            setAdded(one);
            setAdding(false);
            void associations.refetch();
          }}
          onCancel={(told) => {
            setListed(told);
            setAdding(false);
          }}
        />
      );
    }
    return (
      <div className="add-association-open">
        <button
          type="button"
          ref={opener}
          onClick={() => {
            setAdded(null);
            setListed(null);
            setAdding(true);
          }}
        >
          {ADD_AN_ASSOCIATION}
        </button>
        {listed !== null && <p role="status">{listed}</p>}
        {added !== null && (
          <p role="status">
            {added.name} was added.
            {entry.data?.open === true && (
              <>
                {" "}
                <Link to={`/associations/${added.id}/documents`}>
                  Add its documents
                </Link>
              </>
            )}
          </p>
        )}
      </div>
    );
  }

  function content() {
    if (associations.isPending) {
      return <p className="status">Loading associations…</p>;
    }
    if (associations.isError) {
      return (
        <p className="error" role="alert">
          Could not load associations.{" "}
          <button type="button" onClick={() => associations.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (associations.data.length === 0) {
      return <p className="status">No associations yet</p>;
    }
    const rows = sorted(matching(associations.data, text), column, direction);
    return (
      <>
        {tab !== null && (
          <p className="list-note">
            {`Choose an association to open its ${tab.label} page.`}
          </p>
        )}
        <div className="filters association-search">
          <label>
            Search associations
            <input
              type="search"
              value={text}
              maxLength={SEARCH_LENGTH}
              onChange={(event) => search(event.target.value)}
            />
          </label>
        </div>
        {rows.length === 0 ? (
          <p className="status">No association matches.</p>
        ) : (
          <>
            <div className="table-card">
              <table className="associations">
                <thead>
                  <tr>
                    {COLUMNS.map((heading) => (
                      <th
                        key={heading.sort}
                        scope="col"
                        className={heading.number ? "number" : undefined}
                        aria-sort={
                          heading !== column
                            ? undefined
                            : direction === "asc"
                              ? "ascending"
                              : "descending"
                        }
                      >
                        <button
                          type="button"
                          className="sort"
                          onClick={() => press(heading)}
                        >
                          {heading.label}
                          {heading === column && (
                            <SortArrow descending={direction === "desc"} />
                          )}
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>{rows.map(row)}</tbody>
              </table>
            </div>
            <p className="list-note">
              Operating cash and reserve cash are the balances at the end of the
              month the books are closed through.
            </p>
          </>
        )}
      </>
    );
  }

  function row(association: Row) {
    return (
      <tr key={association.id}>
        <td>
          {/* The one link of a row to a page: the trial balance, or the
              tab a person came from. Text, never set as HTML. */}
          <Link
            to={`/associations/${association.id}/${tab?.segment ?? "trial-balance"}`}
          >
            {association.name}
          </Link>
        </td>
        <td>
          <span className={`${pillOf(ASSOCIATION_KIND)} kind`}>
            {association.kind}
          </span>
        </td>
        <td>{association.state}</td>
        <td className="number">{association.unit_count}</td>
        <td className="number">
          {association.waiting > 0 ? (
            <Link to={`/work?association_id=${association.id}`}>
              {association.waiting}
            </Link>
          ) : (
            "0"
          )}
        </td>
        <td>{closedThrough(association)}</td>
        <td className="number">{cashText(association.operating_cash_cents)}</td>
        <td className="number">{cashText(association.reserve_cash_cents)}</td>
      </tr>
    );
  }
}

/** The month the books are closed through, in words; or a quiet pill that
 * says no month is closed, or that there are no books. */
function closedThrough(association: Row) {
  if (association.closed_through !== null) {
    return monthInWords(association.closed_through);
  }
  const state =
    association.open_from === null ? BOOKS.no_books : BOOKS.no_month_closed;
  return <span className={pillClass(state)}>{state.text}</span>;
}

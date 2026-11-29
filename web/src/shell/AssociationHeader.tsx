// The header of an association: which association a person is in, above the
// tabs of its pages (docs/specs/u1-the-association-in-view.md). It holds the
// association's name, its kind, the number of its units and where its
// books stand, and a link that leads to the associations with the tab a
// person is on, so that another association opens on the same tab.
//
// It asks one reading, when an association is entered, and not again while
// a person moves between its tabs. The tabs and the page do not wait for
// it: while it waits and when its request fails it says so, quietly.
import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { monthInWords } from "../pages/packetText";
import { ASSOCIATION_KIND, BOOKS, pillClass, pillOf } from "../states";

type AssociationInView = components["schemas"]["AssociationInViewOut"];

/**
 * The key of the header's query for one association. A page that closes or
 * opens a month invalidates it after its command, so that the header does
 * not stand behind the page.
 */
export function associationHeaderKey(associationId: string): string[] {
  return ["association-header", associationId];
}

/** Where the books stand, in words: the latest closed month and the
 * earliest open one. Each phrase is the whole text of its element, and
 * where a month is missing a quiet pill says so in its place. */
function books(association: AssociationInView): ReactNode {
  const { closed_through: closed, open_from: open } = association;
  if (closed === null && open === null) {
    return (
      <span className={pillClass(BOOKS.no_books)}>{BOOKS.no_books.text}</span>
    );
  }
  return (
    <>
      {closed === null ? (
        <span className={pillClass(BOOKS.no_month_closed)}>
          {BOOKS.no_month_closed.text}
        </span>
      ) : (
        <span className="header-fact">{`Closed through ${monthInWords(closed)}`}</span>
      )}
      {open === null ? (
        <span className={pillClass(BOOKS.no_month_open)}>
          {BOOKS.no_month_open.text}
        </span>
      ) : (
        <span className="header-fact">{`Open from ${monthInWords(open)}`}</span>
      )}
    </>
  );
}

export function AssociationHeader({
  associationId,
  segment,
}: {
  /** The association the address names. */
  associationId: string;
  /** The part of the address the tabs are marked by. */
  segment: string;
}) {
  // No answer is kept as fresh: the reading is asked when the header is
  // first drawn for an association, which is when the association is
  // entered. Between its tabs the header stays as it is, and asks nothing.
  const association = useQuery({
    queryKey: associationHeaderKey(associationId),
    queryFn: async (): Promise<AssociationInView | null> => {
      const { data, response } = await api.GET(
        "/api/work/associations/{association_id}",
        { params: { path: { association_id: associationId } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404 || response.status === 422) {
        // Not a failure: the address names no association of the company.
        return null;
      }
      throw new Error(`GET the association answered ${response.status}`);
    },
  });

  return (
    <section className="association-header" aria-label="Association in view">
      {content()}
      {/* The tab and nothing else: no id, month, account, filter or search
          is carried to the list. */}
      <Link to={`/associations?${new URLSearchParams({ tab: segment })}`}>
        Change association
      </Link>
    </section>
  );

  function content() {
    if (association.isPending) {
      return <p className="header-status">Loading the association…</p>;
    }
    if (association.isError) {
      // No alert: the tabs and the page work without the header.
      return (
        <p className="header-status">
          Could not load the association.{" "}
          <button type="button" onClick={() => association.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const data = association.data;
    if (data === null) {
      return <p className="header-status">No such association.</p>;
    }
    return (
      <>
        {/* Text, as the server sent it: never set as HTML. */}
        <h2>{data.name}</h2>
        <span className={`${pillOf(ASSOCIATION_KIND)} kind`}>{data.kind}</span>
        <span className="header-fact">
          {data.unit_count === 1 ? "1 unit" : `${data.unit_count} units`}
        </span>
        {books(data)}
      </>
    );
  }
}

// The shell of the staff's screens: the side navigation, the header and the
// tabs of an association, and `main` with the page
// (docs/specs/d1-look-of-the-screens.md). It reads a person's place from
// the address alone, and its own code asks the server nothing. On a page
// of an association it draws the header of
// docs/specs/u1-the-association-in-view.md above the tabs, which asks one
// reading to say which association a person is in. Below 900px the links
// of Main stand in one row that scrolls sideways; the shell keeps the
// marked link in view there
// (docs/specs/c1-agents-in-view-and-small-repairs.md).
import { type ReactNode, useLayoutEffect, useRef } from "react";
import { Link, useLocation } from "react-router";
import { AssociationHeader } from "./AssociationHeader";
import {
  AgentsIcon,
  AssociationsIcon,
  AuditIcon,
  InboxIcon,
  Mark,
  QuestionnairesIcon,
  TodayIcon,
  VendorsIcon,
  WorkIcon,
} from "./marks";

/**
 * The eight places of the side navigation, in its order. A place is marked
 * on its own address and on every address under it: the run of an agent is
 * under `/agents`, as the pages of an association are under
 * `/associations`. A vendor belongs to the company and to no association,
 * so a vendor's page is under `/vendors` and has no tabs.
 */
const PLACES = [
  { to: "/today", label: "Today", Icon: TodayIcon },
  { to: "/work", label: "Work", Icon: WorkIcon },
  { to: "/associations", label: "Associations", Icon: AssociationsIcon },
  { to: "/vendors", label: "Vendors", Icon: VendorsIcon },
  { to: "/invoices", label: "Invoice inbox", Icon: InboxIcon },
  {
    to: "/questionnaires",
    label: "Lender questionnaires",
    Icon: QuestionnairesIcon,
  },
  { to: "/agents", label: "Agents", Icon: AgentsIcon },
  { to: "/audit", label: "Audit log", Icon: AuditIcon },
];

/**
 * The eight pages of an association, in the order of the tabs. `segment`
 * is the part of a page's address after the association's id. A packet is
 * under `board-packets` and a document under `documents`, so each has the
 * tab of its list. The list of the associations reads them, to open the
 * tab a person came from.
 */
export const TABS = [
  { segment: "trial-balance", label: "Trial balance" },
  { segment: "bills", label: "Bills" },
  { segment: "bank", label: "Bank" },
  { segment: "close", label: "Close" },
  { segment: "statements", label: "Statements" },
  { segment: "board-packets", label: "Board packets" },
  { segment: "owners", label: "Owners" },
  { segment: "documents", label: "Documents" },
];

// The room the row of links keeps around a link, in pixels, as the style
// sheet gives it.
const ROW_ROOM = 4;

/**
 * Where the row of links must stand for one of its links to be wholly in
 * it, with `room` on each side: the nearest such place to where it stands.
 * `left` is how far the row is scrolled and `width` how much of it shows;
 * `start` and `end` are the link's two edges, measured from the start of
 * what the row scrolls. The link's start is looked at first, and then its
 * end. The values are compared as they are given, and only an answer that
 * moves the row is rounded: down for a move towards the start, which never
 * goes below 0, and up for a move towards the end.
 */
export function rowPositionFor(
  left: number,
  width: number,
  start: number,
  end: number,
  room: number,
): number {
  if (start - room < left) {
    return Math.max(0, Math.floor(start - room));
  }
  if (end + room > left + width) {
    return Math.ceil(end + room - width);
  }
  return left;
}

/** Whether a path is `place` itself or a path under it. */
export function isAtOrUnder(pathname: string, place: string): boolean {
  return pathname === place || pathname.startsWith(`${place}/`);
}

/**
 * The association a path is under and which of its pages it names, read
 * from `/associations/<id>/<page>` and everything under that; null for
 * every other path, `/associations` among them.
 */
export function associationPlace(
  pathname: string,
): { associationId: string; segment: string } | null {
  const [, first, associationId, segment] = pathname.split("/");
  if (first !== "associations" || !associationId || !segment) {
    return null;
  }
  return { associationId, segment };
}

export function Shell({
  email,
  onSignOut,
  children,
}: {
  /** The email of the staff member who is signed in. */
  email: string;
  onSignOut: () => void;
  /** The page. */
  children: ReactNode;
}) {
  const { pathname } = useLocation();
  const place = associationPlace(pathname);
  const places = useRef<HTMLElement>(null);
  // The path the row of links was last looked at for.
  const lookedAt = useRef<string | null>(null);

  // When the shell is first drawn, and whenever the path changes: where the
  // links stand in a row that scrolls, as they do in a narrow window, the
  // row is moved so that the marked link is wholly in it. Nothing but the
  // row's own position is set, so the window stays where it is and so does
  // the keyboard's place. A row that does not scroll is left alone, and so
  // is a row a person has moved, until the path changes.
  useLayoutEffect(() => {
    if (lookedAt.current === pathname) {
      return;
    }
    lookedAt.current = pathname;
    const row = places.current;
    const marked = row?.querySelector('a[aria-current="page"]');
    if (!row || !marked || row.scrollWidth <= row.clientWidth) {
      return;
    }
    // The link's edges, from the start of what the row scrolls.
    const link = marked.getBoundingClientRect();
    const start =
      link.left -
      row.getBoundingClientRect().left -
      row.clientLeft +
      row.scrollLeft;
    const position = rowPositionFor(
      row.scrollLeft,
      row.clientWidth,
      start,
      start + link.width,
      ROW_ROOM,
    );
    if (position !== row.scrollLeft) {
      row.scrollLeft = position;
    }
  });

  return (
    <div className="shell">
      {/* The side navigation is the app's header, so that what hides the
          header on paper hides it. */}
      <header className="app-header side">
        <span className="brand">
          <Mark />
          homeagent
        </span>
        <nav className="places" aria-label="Main" ref={places}>
          {PLACES.map((entry) => (
            <Link
              key={entry.to}
              to={entry.to}
              aria-current={
                isAtOrUnder(pathname, entry.to) ? "page" : undefined
              }
            >
              <entry.Icon />
              {entry.label}
            </Link>
          ))}
        </nav>
        <span className="who">{email}</span>
        <button type="button" onClick={onSignOut}>
          Sign out
        </button>
      </header>
      <div className="shell-content">
        {/* Above the tabs and outside `main`: which association a person
            is in. The header asks for it; the shell does not. */}
        {place !== null && (
          <AssociationHeader
            associationId={place.associationId}
            segment={place.segment}
          />
        )}
        {/* Above `main` and outside it: the tabs are not part of a page. */}
        {place !== null && (
          <nav className="tabs" aria-label="Association">
            {TABS.map((tab) => (
              <Link
                key={tab.segment}
                to={`/associations/${place.associationId}/${tab.segment}`}
                aria-current={
                  place.segment === tab.segment ? "page" : undefined
                }
                // A tab that was pressed with a pointer gives the keyboard's
                // place up, so that no outline stays on it once a key is
                // pressed. A click made with a pointer counts its presses;
                // one made with Enter counts none, and that tab keeps the
                // keyboard's place and its outline.
                onClick={(event) => {
                  if (event.detail > 0) {
                    event.currentTarget.blur();
                  }
                }}
              >
                {tab.label}
              </Link>
            ))}
          </nav>
        )}
        <main>{children}</main>
      </div>
    </div>
  );
}

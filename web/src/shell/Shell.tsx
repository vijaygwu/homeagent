// The shell of the staff's screens: the side navigation, the header and the
// tabs of an association, and `main` with the page
// (docs/specs/d1-look-of-the-screens.md). It reads a person's place from
// the address alone, and asks the server two things and no other. On a
// page of an association it draws the header of
// docs/specs/u1-the-association-in-view.md above the tabs, which asks one
// reading to say which association a person is in. And beside six of
// its links it shows how many things wait there, from the one reading
// `./waiting.ts` holds, which says when it is asked
// (docs/specs/u5-rows-that-name-the-thing.md). Below 900px the links
// of Main stand in one row that scrolls sideways; the shell keeps the
// marked link in view there
// (docs/specs/c1-agents-in-view-and-small-repairs.md).
import { type ReactNode, useLayoutEffect, useRef } from "react";
import { Link, useLocation } from "react-router";
import { NOT_FINISHED } from "../states";
import { AssociationHeader } from "./AssociationHeader";
import {
  AgentsIcon,
  ArchitecturalRequestsIcon,
  AssociationsIcon,
  AuditIcon,
  InboxIcon,
  Mark,
  OwnerEmailsIcon,
  OwnerQuestionsIcon,
  QuestionnairesIcon,
  StaffIcon,
  TodayIcon,
  VendorsIcon,
  WorkIcon,
} from "./marks";
import { useWaiting, type Waiting } from "./waiting";

/**
 * The twelve places of the side navigation, in its order. A place is marked
 * on its own address and on every address under it: the run of an agent is
 * under `/agents`, as the pages of an association are under
 * `/associations`. A vendor belongs to the company and to no association,
 * so a vendor's page is under `/vendors` and has no tabs.
 *
 * Six places show how many things wait there: `counts` names the figures
 * of the shell's reading that are the place's own, the numbers its page
 * counts, and the shell adds them. The invoice inbox has two, one for each
 * of its tabs (docs/specs/m3-6-a-vendor-sends-an-invoice.md), and every
 * other place one. The seventh, the owners' emails, counts those that are not
 * finished (docs/specs/m4-2-1-owner-emails.md), and so does the eighth, the
 * questions owners asked in the portal
 * (docs/specs/m4-3-homeowner-assistant.md), and the ninth, what they asked
 * to change about their homes
 * (docs/specs/m2-3-architectural-requests.md). The twelfth, the staff, counts
 * nothing (docs/specs/n1-names-and-records.md).
 */
const PLACES: {
  to: string;
  label: string;
  Icon: () => ReactNode;
  counts?: readonly (keyof Waiting)[];
}[] = [
  { to: "/today", label: "Today", Icon: TodayIcon },
  { to: "/work", label: "Work", Icon: WorkIcon, counts: ["work"] },
  { to: "/associations", label: "Associations", Icon: AssociationsIcon },
  { to: "/vendors", label: "Vendors", Icon: VendorsIcon },
  {
    to: "/invoices",
    label: "Invoice inbox",
    Icon: InboxIcon,
    counts: ["invoice_emails", "vendor_submissions"],
  },
  {
    to: "/questionnaires",
    label: "Lender questionnaires",
    Icon: QuestionnairesIcon,
    counts: ["questionnaires"],
  },
  {
    to: "/owner-emails",
    label: "Owner emails",
    Icon: OwnerEmailsIcon,
    counts: ["owner_emails"],
  },
  {
    to: "/owner-questions",
    label: "Owner questions",
    Icon: OwnerQuestionsIcon,
    counts: ["owner_questions"],
  },
  {
    to: "/architectural-requests",
    label: "Architectural requests",
    Icon: ArchitecturalRequestsIcon,
    counts: ["architectural_requests"],
  },
  { to: "/agents", label: "Agents", Icon: AgentsIcon },
  { to: "/audit", label: "Audit log", Icon: AuditIcon },
  { to: "/staff", label: "Staff", Icon: StaffIcon },
];

/**
 * What a count counts, in words that follow the number for assistive
 * technology and are not drawn. Work counts its items, as Today writes a
 * square. The five lists count what is not finished, the word their
 * filters open on, which is the one table's.
 */
function countedAs(counts: readonly (keyof Waiting)[], count: number): string {
  if (counts.includes("work")) {
    return count === 1 ? " item waiting" : " items waiting";
  }
  return ` ${NOT_FINISHED}`;
}

/** The id of a place's count, by which its link names it as its
 * description. */
function countId(to: string): string {
  return `place-count${to.replace("/", "-")}`;
}

/**
 * The eleven pages of an association, in the order of the tabs. `segment`
 * is the part of a page's address after the association's id. A packet is
 * under `board-packets` and a document under `documents`, so each has the
 * tab of its list, and so has a saved plan under `reserve-plan`
 * (docs/specs/f1-reserve-fund-planner.md). A round, a violation and the
 * rule lines are under `inspections` (docs/specs/m4-7-1-inspections.md).
 * The list of the associations reads them, to open the tab a person came
 * from.
 */
export const TABS = [
  { segment: "trial-balance", label: "Trial balance" },
  { segment: "bills", label: "Bills" },
  { segment: "bank", label: "Bank" },
  { segment: "close", label: "Close" },
  { segment: "statements", label: "Statements" },
  { segment: "board-packets", label: "Board packets" },
  { segment: "reserve-plan", label: "Reserve plan" },
  { segment: "owners", label: "Owners" },
  { segment: "documents", label: "Documents" },
  { segment: "rule-sheet", label: "Rule sheet" },
  { segment: "inspections", label: "Inspections" },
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
  label,
  onSignOut,
  children,
}: {
  /** What the staff member who is signed in is called: the name where one
   * is set and the email where none is, as the server sent it. */
  label: string;
  onSignOut: () => void;
  /** The page. */
  children: ReactNode;
}) {
  const { pathname } = useLocation();
  const place = associationPlace(pathname);
  const places = useRef<HTMLElement>(null);
  // The path the row of links was last looked at for.
  const lookedAt = useRef<string | null>(null);
  // Where the row stood when the shell last looked at it: where the shell
  // put it, or left it.
  const stoodAt = useRef<number | null>(null);
  // Whether the counts have arrived once.
  const counted = useRef(false);
  // The counts beside five links, or nothing while they are on their way
  // and when they could not be read: the links work without them.
  const waiting = useWaiting();

  // When the shell is first drawn, and whenever the path changes: where the
  // links stand in a row that scrolls, as they do in a narrow window, the
  // row is moved so that the marked link is wholly in it. Nothing but the
  // row's own position is set, so the window stays where it is and so does
  // the keyboard's place. A row that does not scroll is left alone, and so
  // is a row a person has moved, until the path changes.
  //
  // A count makes a link wider, so the row is looked at once more when the
  // counts first arrive, and only if it still stands where the shell last
  // put it or left it. An answer that comes later, after a page said that
  // what waits has changed, moves nothing.
  useLayoutEffect(() => {
    const row = places.current;
    const firstCounts = waiting !== undefined && !counted.current;
    if (waiting !== undefined) {
      counted.current = true;
    }
    const untouched = row !== null && row.scrollLeft === stoodAt.current;
    if (lookedAt.current === pathname && !(firstCounts && untouched)) {
      return;
    }
    lookedAt.current = pathname;
    if (row !== null) {
      stoodAt.current = row.scrollLeft;
    }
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
    // Where the row now stands, as the row itself says it.
    stoodAt.current = row.scrollLeft;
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
          {PLACES.map((entry) => {
            // How many things wait at this place: nothing for a place that
            // counts none, while the reading is on its way and when it
            // failed. A count of zero is not drawn.
            const { counts } = entry;
            const count = (counts ?? []).reduce(
              (sum, figure) => sum + (waiting?.[figure] ?? 0),
              0,
            );
            return (
              <Link
                key={entry.to}
                to={entry.to}
                aria-current={
                  isAtOrUnder(pathname, entry.to) ? "page" : undefined
                }
                // A place keeps its name: the count is the link's
                // description, and no part of its name.
                aria-describedby={count > 0 ? countId(entry.to) : undefined}
              >
                <entry.Icon />
                <span className="place-label">{entry.label}</span>
                {counts !== undefined && count > 0 && (
                  <span
                    className="place-count"
                    id={countId(entry.to)}
                    aria-hidden="true"
                  >
                    {count}
                    <span className="visually-hidden">
                      {countedAs(counts, count)}
                    </span>
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
        <span className="who">{label}</span>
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

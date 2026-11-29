// The shell of the staff's screens: the side navigation, the tabs of an
// association and `main` with the page (docs/specs/d1-look-of-the-screens.md).
// It is drawn from the address alone and asks the server nothing: an
// association's name is on the page, where the page shows it, and not in
// the tabs.
import type { ReactNode } from "react";
import { Link, useLocation } from "react-router";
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
 * tab of its list.
 */
const TABS = [
  { segment: "trial-balance", label: "Trial balance" },
  { segment: "bills", label: "Bills" },
  { segment: "bank", label: "Bank" },
  { segment: "close", label: "Close" },
  { segment: "statements", label: "Statements" },
  { segment: "board-packets", label: "Packets" },
  { segment: "owners", label: "Owners" },
  { segment: "documents", label: "Documents" },
];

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
  return (
    <div className="shell">
      {/* The side navigation is the app's header, so that what hides the
          header on paper hides it. */}
      <header className="app-header side">
        <span className="brand">
          <Mark />
          homeagent
        </span>
        <nav className="places" aria-label="Main">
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

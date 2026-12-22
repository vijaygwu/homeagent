// The mark of homeagent, the twelve icons of the side navigation and the
// arrow of a sorted column, drawn here as SVG for this product: no font,
// image or icon file is used. Each is decoration: it is hidden from
// assistive technology and holds no text, so a link's or a heading's name
// is its words. Their colours come from the style sheet.
import type { ReactNode } from "react";

/** The mark: a house with a light in it, on a rounded square. */
export function Mark() {
  return (
    <svg
      className="mark"
      width="30"
      height="30"
      viewBox="0 0 30 30"
      aria-hidden="true"
      focusable="false"
    >
      <rect className="mark-ground" width="30" height="30" rx="9" />
      <path className="mark-line" d="M9 14.6 15 9.75l6 4.85" />
      <path className="mark-line" d="M11.25 13.5v6h7.5v-6" />
      <circle className="mark-light" cx="15" cy="16.5" r="1.05" />
    </svg>
  );
}

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg
      className="icon"
      width="19"
      height="19"
      viewBox="0 0 24 24"
      aria-hidden="true"
      focusable="false"
    >
      {children}
    </svg>
  );
}

/** A leaf of a calendar with one day marked: today. */
export function TodayIcon() {
  return (
    <Icon>
      <rect x="4" y="5.5" width="16" height="14.5" rx="1.8" />
      <path d="M4 10.5h16M8.5 3.5v4M15.5 3.5v4" />
      <rect x="8" y="13.5" width="3.2" height="3.2" rx="0.6" />
    </Icon>
  );
}

/** A list with its lines ticked off: the work. */
export function WorkIcon() {
  return (
    <Icon>
      <path d="M4 6.6 5.6 8.2 8.6 5.2M4 12.6l1.6 1.6 3-3" />
      <path d="M12 6.8h8M12 12.8h8M4.5 18.8h15.5" />
    </Icon>
  );
}

/** Four tiles: the associations. */
export function AssociationsIcon() {
  return (
    <Icon>
      <rect x="3.5" y="3.5" width="7" height="7" rx="1.6" />
      <rect x="13.5" y="3.5" width="7" height="7" rx="1.6" />
      <rect x="3.5" y="13.5" width="7" height="7" rx="1.6" />
      <rect x="13.5" y="13.5" width="7" height="7" rx="1.6" />
    </Icon>
  );
}

/** A toolbox: the vendors. */
export function VendorsIcon() {
  return (
    <Icon>
      <rect x="3.5" y="8.5" width="17" height="11" rx="1.6" />
      <path d="M9 8.5V6.6A1.6 1.6 0 0 1 10.6 5h2.8A1.6 1.6 0 0 1 15 6.6v1.9" />
      <path d="M3.5 13h17M12 11.5v3" />
    </Icon>
  );
}

/** A tray: the invoice inbox. */
export function InboxIcon() {
  return (
    <Icon>
      <path d="M4 13.5 6.2 6h11.6L20 13.5V18a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18z" />
      <path d="M4 13.5h4.5l1 2.5h5l1-2.5H20" />
    </Icon>
  );
}

/** A clipboard with a question on it, drawn and not written: the lender
 * questionnaires. */
export function QuestionnairesIcon() {
  return (
    <Icon>
      <path d="M9 5.5H7A1.5 1.5 0 0 0 5.5 7v11.5A1.5 1.5 0 0 0 7 20h10a1.5 1.5 0 0 0 1.5-1.5V7A1.5 1.5 0 0 0 17 5.5h-2" />
      <rect x="9" y="3.5" width="6" height="4" rx="1.2" />
      <path d="M10.2 11.9a1.9 1.9 0 1 1 2.8 1.7c-.6.3-1 .7-1 1.4" />
      <path d="M12 17.3v.01" />
    </Icon>
  );
}

/** An envelope with a reply's arrow coming back out of its corner: the
 * owners' emails. */
export function OwnerEmailsIcon() {
  return (
    <Icon>
      <path d="M20.5 11.5V7A1.5 1.5 0 0 0 19 5.5H5A1.5 1.5 0 0 0 3.5 7v10A1.5 1.5 0 0 0 5 18.5h6.5" />
      <path d="M3.9 6.4 12 12.5l8.1-6.1" />
      <path d="M21 17.5h-6.5M17 15l-2.5 2.5L17 20" />
    </Icon>
  );
}

/** A house with a question beside it, drawn and not written: the questions
 * owners asked in the portal. */
export function OwnerQuestionsIcon() {
  return (
    <Icon>
      <path d="M3.5 11 10 5.5l4 3.4" />
      <path d="M5.5 9.6v8.9h7" />
      <path d="M15.4 12.4a2.3 2.3 0 1 1 3.4 2c-.7.4-1.2.9-1.2 1.7" />
      <path d="M17.6 18.9v.01" />
    </Icon>
  );
}

/** A house with a pencil beside it: the requests to change the outside of a
 * home. */
export function ArchitecturalRequestsIcon() {
  return (
    <Icon>
      <path d="M3.5 11 10 5.5l4 3.4" />
      <path d="M5.5 9.6v8.9h5" />
      <path d="M13.6 19.6l.6-2.7 5-5a1.45 1.45 0 0 1 2.1 2.1l-5 5z" />
    </Icon>
  );
}

/** A spark and a smaller one beside it: the agents. */
export function AgentsIcon() {
  return (
    <Icon>
      <path d="M10.5 4.5 12.3 9.2 17 11l-4.7 1.8-1.8 4.7-1.8-4.7L4 11l4.7-1.8z" />
      <path d="M18 15.5v4M16 17.5h4" />
    </Icon>
  );
}

/**
 * The arrow of a sorted column, beside its heading: it points up where the
 * column rises down the page, A to Z or smallest first, and down where it
 * falls. Decoration, as the icons are: the heading's `aria-sort` says the
 * order to assistive technology.
 */
export function SortArrow({ descending }: { descending: boolean }) {
  return (
    <svg
      className="sort-arrow"
      width="10"
      height="10"
      viewBox="0 0 10 10"
      aria-hidden="true"
      focusable="false"
    >
      <path
        d={descending ? "M5 1.5v7M2 5.5l3 3 3-3" : "M5 8.5v-7M2 4.5l3-3 3 3"}
      />
    </svg>
  );
}

/** A sheet with lines on it: the audit log. */
export function AuditIcon() {
  return (
    <Icon>
      <rect x="5.5" y="4.5" width="13" height="15" rx="1.6" />
      <path d="M9 9h6M9 12.5h6M9 16h3.5" />
    </Icon>
  );
}

/** Two people, a head and shoulders each, one behind the other: the
 * staff. */
export function StaffIcon() {
  return (
    <Icon>
      <circle cx="9.5" cy="8.5" r="3.2" />
      <path d="M3.5 19.5v-1.2a4.3 4.3 0 0 1 4.3-4.3h3.4a4.3 4.3 0 0 1 4.3 4.3v1.2" />
      <path d="M15.6 5.6a3.2 3.2 0 0 1 0 5.8M18 14.4a4.3 4.3 0 0 1 2.5 3.9v1.2" />
    </Icon>
  );
}

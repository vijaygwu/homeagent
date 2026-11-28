// The mark of homeagent and the six icons of the side navigation, drawn
// here as SVG for this product: no font, image or icon file is used. Each
// is decoration: it is hidden from assistive technology and holds no text,
// so a link's name is its words. Their colours come from the style sheet.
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

/** A tray: the invoice inbox. */
export function InboxIcon() {
  return (
    <Icon>
      <path d="M4 13.5 6.2 6h11.6L20 13.5V18a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18z" />
      <path d="M4 13.5h4.5l1 2.5h5l1-2.5H20" />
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

/** A sheet with lines on it: the audit log. */
export function AuditIcon() {
  return (
    <Icon>
      <rect x="5.5" y="4.5" width="13" height="15" rx="1.6" />
      <path d="M9 9h6M9 12.5h6M9 16h3.5" />
    </Icon>
  );
}

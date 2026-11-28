// The mark of homeagent and the four icons of the side navigation, drawn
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

/** A sheet with lines on it: the audit log. */
export function AuditIcon() {
  return (
    <Icon>
      <rect x="5.5" y="4.5" width="13" height="15" rx="1.6" />
      <path d="M9 9h6M9 12.5h6M9 16h3.5" />
    </Icon>
  );
}

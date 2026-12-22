// The two tabs of the invoice inbox
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md): **Email**, the emails that
// were taken in, and **From vendors**, the invoices vendors sent from their
// portal. Each shows its own count of what is not finished, from the
// shell's reading, and the count beside the side link is the sum of the two.
import { Link, useLocation } from "react-router";
import { isAtOrUnder } from "../../shell/Shell";
import { useWaitingHeld, type Waiting } from "../../shell/waiting";
import { NOT_FINISHED } from "../../states";
import { FROM_VENDORS } from "./reading";

const TABS: { to: string; label: string; counts: keyof Waiting }[] = [
  { to: "/invoices", label: "Email", counts: "invoice_emails" },
  { to: FROM_VENDORS, label: "From vendors", counts: "vendor_submissions" },
];

export function InboxTabs() {
  const { pathname } = useLocation();
  const waiting = useWaitingHeld();
  const shown = isAtOrUnder(pathname, FROM_VENDORS)
    ? FROM_VENDORS
    : "/invoices";
  return (
    <nav className="inbox-tabs" aria-label="Invoices">
      {TABS.map(({ to, label, counts }) => {
        // A count of zero is not drawn, as beside the side links.
        const count = waiting?.[counts] ?? 0;
        const id = `tab-count-${counts}`;
        return (
          <Link
            key={to}
            to={to}
            aria-current={to === shown ? "page" : undefined}
            // The tab keeps its name: the count is its description.
            aria-describedby={count > 0 ? id : undefined}
          >
            {label}
            {count > 0 && (
              <span className="tab-count" id={id} aria-hidden="true">
                {count}
                <span className="visually-hidden"> {NOT_FINISHED}</span>
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );
}

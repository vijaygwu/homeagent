// The month of the two money pages (docs/specs/u6-money-pages.md): a link
// to the month before, the field that chooses a month, with its choices in
// words, and a link to the month after. The Bank reconciliation page and
// the Statements page choose their month with it, as the Trial balance
// chooses its own, which keeps its copy: a test holds the three to the same
// words, the same classes and the same order.
//
// It draws the three as they stand in a row of fields and nothing around
// them, so that a page puts them into its own `div.filters`, with the
// month's state after them. The state is the page's: this file writes no
// class of a pill.
import { Link } from "react-router";
import type { components } from "../api/schema";
import { monthInWords } from "../dates";

type Period = components["schemas"]["PeriodOut"];

export function MonthControl({
  periods,
  period,
  addressOf,
  onChoose,
}: {
  /** The ledger's months, in order. */
  periods: Period[];
  /** The month shown: the label of one of them. */
  period: string;
  /** The same page with another month: its address, written whole. */
  addressOf: (label: string) => string;
  /** What the field does when a month is chosen in it. */
  onChoose: (label: string) => void;
}) {
  // The ledger's month before the one shown and the month after it: at
  // its first month there is none before, and at its last none after.
  const at = periods.findIndex((option) => option.label === period);
  const previous = at > 0 ? periods[at - 1] : undefined;
  const next = at >= 0 ? periods[at + 1] : undefined;
  return (
    <>
      {previous !== undefined && (
        <Link className="month-link" to={addressOf(previous.label)}>
          Previous month
        </Link>
      )}
      <label>
        Month
        <select
          className="month-select"
          value={period}
          onChange={(event) => onChoose(event.target.value)}
        >
          {periods.map((option) => (
            <option key={option.label} value={option.label}>
              {monthInWords(option.label)}
            </option>
          ))}
        </select>
      </label>
      {next !== undefined && (
        <Link className="month-link" to={addressOf(next.label)}>
          Next month
        </Link>
      )}
    </>
  );
}

// The twelve months by their names, in order, for a field that asks for one
// and a rule that names one (docs/specs/m5-1-association-onboarding.md).
import { monthInWords } from "./packetText";

/** The name of a month from 1 to 12. */
export function monthName(month: number): string {
  // A month in words ends in a space and the year.
  return monthInWords(`2000-${String(month).padStart(2, "0")}`).slice(0, -5);
}

export const MONTH_NUMBERS: readonly number[] = Array.from(
  { length: 12 },
  (_, at) => at + 1,
);

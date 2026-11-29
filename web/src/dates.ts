// A day and a month in words: the one place for both
// (docs/specs/u2-bills-and-trial-balance.md). The Bills page and the Trial
// balance page write every day and every month through this file.
//
// Both arrive as text and are read as text. Nothing here builds a calendar
// object, so that no time zone of a browser can move a day or a month. A
// test holds this file to that.
import { monthInWords } from "./pages/packetText";

// A month in words is the function the board packets have, and is not
// written a second time: it writes the month's whole name and the year.
export { monthInWords };

// Four digits, a month from 01 to 12 and a day from 01 to 31.
const DAY = /^([0-9]{4})-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$/;

/**
 * A day in words: "2025-02-26" is "Feb 26, 2025". The first three letters
 * of the month's name, the day with no leading zero, a comma, the year. A
 * text that is not written as such a day is returned as it is.
 */
export function dayInWords(day: string): string {
  const found = DAY.exec(day);
  if (found === null) {
    return day;
  }
  const [, year = "", month = "", date = ""] = found;
  // The month's name is the one a month in words has.
  const name = monthInWords(`${year}-${month}`).slice(0, 3);
  return `${name} ${date.replace(/^0/, "")}, ${year}`;
}

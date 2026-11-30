// What the browser tests of who checked and what was sent hold their
// pages to (docs/specs/r1-who-checked-and-what-was-sent.md, R1-34): worked
// out here from the world's own files, which the `e2e` service sees at
// /repo, and from nothing the product answers.
//
// A staff member's label is `n1`'s helper's, which reads the world's two
// files: this file writes no name of the world itself. The payments a
// person made are counted from `events.jsonl`: the `vendor_payment_issued`
// events of one association dated in one month whose `paid_by` is that
// staff member's key. The rule of the count is written out here again, on
// purpose, and the Bank reading's own count is not read.
import { readFileSync } from "node:fs";
import { labelOf } from "./zz-names-file";

const WORLD_DIR = "/repo/var/world/seed-1-full";

type World = {
  company: { key: string; name: string };
  staff: { key: string; email: string; role: string }[];
};

type PaymentEvent = {
  type: string;
  date: string;
  association: string;
  paid_by?: string;
};

function world(): World {
  return JSON.parse(readFileSync(`${WORLD_DIR}/world.json`, "utf8")) as World;
}

/** The management company's name, as `world.json` gives it. */
export function companyName(): string {
  return world().company.name;
}

/** The key of the staff member who signs in with this email. */
export function staffKeyOf(email: string): string {
  const found = world().staff.filter((member) => member.email === email);
  if (found.length !== 1) {
    throw new Error(`world.json holds ${found.length} staff members ${email}`);
  }
  return (found[0] as { key: string }).key;
}

/** A person's label, as the pages show one: the name where the world's
 * file of names gives one, and the email where it gives none. */
export function labelFor(email: string): string {
  return labelOf(email);
}

/** How many payments of an association, dated in a month written YYYY-MM,
 * the staff member who signs in with this email made: the events of the
 * world's file, counted here. */
export function paymentsMadeBy(
  email: string,
  association: string,
  period: string,
): number {
  const key = staffKeyOf(email);
  return readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8")
    .split("\n")
    .filter((line) => line !== "")
    .map((line) => JSON.parse(line) as PaymentEvent)
    .filter(
      (event) =>
        event.type === "vendor_payment_issued" &&
        event.association === association &&
        event.date.slice(0, 7) === period &&
        event.paid_by === key,
    ).length;
}

/** The sentence of the reviewer's payments, as the Bank page writes it for
 * a count and a month in words. */
export function paymentsSentence(count: number, month: string): string {
  if (count === 0) {
    return `The reviewer made no payment of this association dated in ${month}.`;
  }
  const payments = count === 1 ? "1 payment" : `${count} payments`;
  return `The reviewer made ${payments} of this association dated in ${month}.`;
}

const MONTH_SHORT = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

/** A day in words, as the pages write it: "2025-03-04" is "Mar 4, 2025".
 * The calendar is the helper's own: the pages' is not used. */
export function dayInWords(day: string): string {
  const [year = "", month = "", date = ""] = day.split("-");
  return `${MONTH_SHORT[Number(month) - 1]} ${Number(date)}, ${year}`;
}

/** The UTC day of a time the server sent, written as ISO 8601 in UTC: its
 * first ten characters. */
export function utcDayOf(time: string): string {
  return time.slice(0, 10);
}

/** The day before a day, both written YYYY-MM-DD. The calendar is the
 * helper's own: the pages' arithmetic is not used. */
export function dayBefore(day: string): string {
  const [year = 0, month = 1, date = 1] = day.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, date - 1))
    .toISOString()
    .slice(0, 10);
}

/** A month in words, as the pages write it: "2025-01" is "January 2025". */
export function monthInWords(period: string): string {
  const [year = "", month = ""] = period.split("-");
  const names = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
  ];
  return `${names[Number(month) - 1]} ${year}`;
}

/** The last day of a month written YYYY-MM, as the line "As of" of the
 * Bank page writes it in full: "As of January 31, 2025". */
export function asOfLine(period: string): string {
  const [year = 0, month = 1] = period.split("-").map(Number);
  const last = new Date(Date.UTC(year, month, 0)).getUTCDate();
  return `As of ${monthInWords(period).replace(" ", ` ${last}, `)}`;
}

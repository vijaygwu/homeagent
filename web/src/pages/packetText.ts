// The small pieces of text the two board packet pages share: a month in
// words, the UTC day of a time, an amount with its zero written out, who
// made or reconciled something, and how a vendor was paid.
//
// Nothing here builds a calendar object from a month or a time: both arrive
// as text, written in UTC, and are read as text, so that no time zone of a
// browser can move a month or a day. A test holds this file to that.
import type { components } from "../api/schema";
import { formatCents } from "../money";

type Maker = components["schemas"]["ActorOut"];
// What a packet's content saved of a person: the shape of a bill's actor,
// with the email the person had when the packet was made.
type SavedActor = components["schemas"]["BillActorOut"];
type Method = components["schemas"]["PacketPaymentOut"]["method"];

const MONTH_NAMES = [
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

/**
 * A month in words, from the two numbers of its label: "2025-02" is
 * "February 2025". A label that is not a year and a month from 01 to 12 is
 * returned as it is.
 */
export function monthInWords(label: string): string {
  const [year = "", month = ""] = label.split("-");
  const name = /^(0[1-9]|1[0-2])$/.test(month)
    ? MONTH_NAMES[Number(month) - 1]
    : undefined;
  return name === undefined || !/^[0-9]{4}$/.test(year)
    ? label
    : `${name} ${year}`;
}

/** The UTC day of a time written as ISO 8601 in UTC: its first ten characters. */
export function utcDay(time: string): string {
  return time.slice(0, 10);
}

/**
 * An amount as the bank page writes its summary: a zero is written out as
 * "0.00", not left empty, and a negative amount has a leading minus sign.
 */
export function amountText(cents: number): string {
  return cents === 0 ? "0.00" : formatCents(cents);
}

/**
 * Who made a packet: a staff member's label, the name where one is set and
 * the email where none is, as the server sent it
 * (docs/specs/n1-names-and-records.md); "An agent" for an agent and "The
 * system" for the system actor. The page works no label out.
 */
export function makerText(maker: Maker): string {
  if (maker.type === "agent") {
    return "An agent";
  }
  if (maker.type === "system") {
    return "The system";
  }
  // A staff member whose row the server could not find has no label to show.
  return maker.label ?? "A staff member";
}

/**
 * Who reconciled a bank account, as a packet's content saved it: a staff
 * member's email, "An agent" for an agent and "The system" for the system
 * actor. A packet shows what it saved, so this line reads as it read when
 * the packet was made, whatever the person is called today.
 */
export function savedActorText(actor: SavedActor): string {
  if (actor.type === "agent") {
    return "An agent";
  }
  if (actor.type === "system") {
    return "The system";
  }
  // A staff member whose email the server could not find has none to show.
  return actor.email ?? "A staff member";
}

const METHOD_TEXT: Record<Method, string> = {
  check: "Check",
  ach: "Bank transfer",
};

/** How a vendor was paid, as the bills page words it. */
export function methodText(method: Method): string {
  return METHOD_TEXT[method];
}

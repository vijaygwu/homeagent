// What the browser test of the vendors' records holds the pages to
// (docs/specs/v2-vendor-records.md, V2-31): each vendor's standing on a
// day, and what `assoc-001` paid a vendor in 2025. Both are worked out
// here from the files beside the world, which the `e2e` service sees at
// /repo, and from nothing the product answers.
//
// The rule of a standing is written out here again, on purpose: of a
// vendor's certificates of one kind of cover, and of its licenses of one
// number, the row recorded last stands, which is the last line of the
// file, since the lines are recorded in file order; a vendor with no tax
// form has none on file; cover or a license that ended before the day has
// expired; one that ends thirty days from the day or fewer expires soon;
// and the first of those five that applies, in that order, is the
// vendor's state.
//
// Two states more follow from what the company requires
// (docs/specs/v3-insurance-required.md): that a vendor has no general
// liability certificate where one is required, after the tax form, and that
// an amount on it is below what is required, after the expired license. No
// vendor of the world is in either, on any day and whatever is required:
// each has such a certificate, which `hasLiability` holds, and no line of
// the file has an amount.
import { readFileSync } from "node:fs";

const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
/** The days that count as soon, as the spec gives them. */
const SOON_DAYS = 30;
/** The threshold for payments made in 2025 and in 2026, in cents, as the
 * spec gives them. */
export const THRESHOLD_2025 = 60_000;
export const THRESHOLD_2026 = 200_000;

export type StandingState =
  | "no_tax_form"
  | "insurance_missing"
  | "insurance_expired"
  | "license_expired"
  | "insurance_below"
  | "insurance_expiring"
  | "license_expiring"
  | "good";

/** The words of a state that is not good, as the pages write them. */
export const STATE_WORDS: Record<Exclude<StandingState, "good">, string> = {
  no_tax_form: "No tax form on file",
  insurance_missing: "No liability insurance on file",
  insurance_expired: "Insurance expired",
  license_expired: "License expired",
  insurance_below: "Insurance below what is required",
  insurance_expiring: "Insurance expires within 30 days",
  license_expiring: "License expires within 30 days",
};

type RecordLine = {
  key: string;
  vendor: string;
  record: "tax_form" | "insurance" | "license";
  received_on?: string;
  tax_classification?: string;
  kind?: string;
  carrier?: string;
  policy_number?: string;
  license_number?: string;
  issued_by?: string;
  expires_on?: string;
};

type WorldVendor = { key: string; name: string; trade: string };

type VendorEvent = {
  type: string;
  date: string;
  association: string;
  vendor: string;
  invoice_number: string;
  amount_cents?: number;
};

function readLines<Line>(name: string, holding = ""): Line[] {
  return readFileSync(`${WORLD_DIR}/${name}`, "utf8")
    .split("\n")
    .filter((line) => line !== "" && line.includes(holding))
    .map((line) => JSON.parse(line) as Line);
}

/** The lines of vendor-records.jsonl, in file order. */
export function recordLines(): RecordLine[] {
  return readLines<RecordLine>("vendor-records.jsonl");
}

/** The world's vendors, by name and then key: the order of the list. */
export function vendorsByName(): WorldVendor[] {
  const world: { vendors: WorldVendor[] } = JSON.parse(
    readFileSync(`${WORLD_DIR}/world.json`, "utf8"),
  );
  const order = (left: string, right: string) =>
    left < right ? -1 : left > right ? 1 : 0;
  return [...world.vendors].sort(
    (left, right) => order(left.name, right.name) || order(left.key, right.key),
  );
}

/** The name of `assoc-001`. */
export function associationName(): string {
  const world: { associations: { key: string; name: string }[] } = JSON.parse(
    readFileSync(`${WORLD_DIR}/world.json`, "utf8"),
  );
  return (
    world.associations.find((entry) => entry.key === ASSOCIATION_KEY)?.name ??
    ""
  );
}

/** The number of a day written YYYY-MM-DD, counted in whole days. */
function dayNumber(day: string): number {
  const [year, month, date] = day.split("-").map(Number);
  return Math.round(
    Date.UTC(year ?? 0, (month ?? 1) - 1, date ?? 1) / 86_400_000,
  );
}

/** The lines of one vendor, in file order. */
export function linesOf(vendor: string, lines = recordLines()): RecordLine[] {
  return lines.filter((line) => line.vendor === vendor);
}

/** The last day of the row that stands of each group, the earliest of
 * them; null with no row. */
function through(rows: RecordLine[], group: (row: RecordLine) => string) {
  const standing = new Map<string, string>();
  for (const row of rows) {
    // A later line of the same group was recorded after: it stands.
    standing.set(group(row), row.expires_on ?? "");
  }
  const days = [...standing.values()].sort();
  return days[0] ?? null;
}

/** Whether a vendor has a certificate of general liability. */
export function hasLiability(vendor: string, lines = recordLines()): boolean {
  return linesOf(vendor, lines).some(
    (line) => line.record === "insurance" && line.kind === "general_liability",
  );
}

/** A vendor's standing on a day, by the rule written out above. */
export function standingOn(
  vendor: string,
  on: string,
  lines = recordLines(),
): StandingState {
  const own = linesOf(vendor, lines);
  if (!own.some((line) => line.record === "tax_form")) {
    return "no_tax_form";
  }
  const insured = through(
    own.filter((line) => line.record === "insurance"),
    (row) => row.kind ?? "",
  );
  const licensed = through(
    own.filter((line) => line.record === "license"),
    (row) => row.license_number ?? "",
  );
  const ended = (day: string | null) => day !== null && day < on;
  const soon = (day: string | null) =>
    day !== null && dayNumber(day) - dayNumber(on) <= SOON_DAYS;
  if (ended(insured)) {
    return "insurance_expired";
  }
  if (ended(licensed)) {
    return "license_expired";
  }
  if (soon(insured)) {
    return "insurance_expiring";
  }
  if (soon(licensed)) {
    return "license_expiring";
  }
  return "good";
}

/** The vendors that are not in good standing on a day, in the order of
 * the list, each with the words of its state. */
export function needingAttention(
  on: string,
): { key: string; name: string; state: StandingState; words: string }[] {
  const lines = recordLines();
  return vendorsByName().flatMap((vendor) => {
    const state = standingOn(vendor.key, on, lines);
    return state === "good"
      ? []
      : [{ ...vendor, state, words: STATE_WORDS[state] }];
  });
}

/** The latest day the association's events were replayed through. */
export function replayedThrough(): string {
  const report: { association: string; through: string }[] = JSON.parse(
    readFileSync(`${WORLD_DIR}/replay-report.json`, "utf8"),
  );
  const days = report
    .filter((run) => run.association === ASSOCIATION_KEY)
    .map((run) => run.through)
    .sort();
  const latest = days[days.length - 1];
  if (!latest) {
    throw new Error("assoc-001 has no run in replay-report.json");
  }
  return latest;
}

/** The association's events dated on or before the day its replay went
 * through. */
function eventsThrough(): VendorEvent[] {
  const day = replayedThrough();
  return readLines<VendorEvent>("events.jsonl", `"${ASSOCIATION_KEY}"`).filter(
    (event) => event.association === ASSOCIATION_KEY && event.date <= day,
  );
}

/** What `assoc-001` paid a vendor in 2025, in cents: the sum of its
 * payments to the vendor dated in 2025, on or before the day its replay
 * went through. */
export function paidIn2025(vendor: string): number {
  return eventsThrough()
    .filter(
      (event) =>
        event.type === "vendor_payment_issued" &&
        event.vendor === vendor &&
        event.date.startsWith("2025-"),
    )
    .reduce((total, event) => total + (event.amount_cents ?? 0), 0);
}

/** One bill of `assoc-001` that waits at the day its replay went through:
 * received by then, and not paid by then. */
export type WaitingBill = {
  vendor: string;
  invoiceNumber: string;
  invoiceDate: string;
  amountCents: number;
  approved: boolean;
};

/** The bills of `assoc-001` that wait at that day, newest invoice first. */
export function waitingBills(): WaitingBill[] {
  const events = eventsThrough();
  const name = (event: VendorEvent) =>
    `${event.vendor} ${event.invoice_number}`;
  const paid = new Set(
    events.filter((event) => event.type === "vendor_payment_issued").map(name),
  );
  const approved = new Set(
    events.filter((event) => event.type === "vendor_bill_approved").map(name),
  );
  return events
    .filter(
      (event) =>
        event.type === "vendor_invoice_received" && !paid.has(name(event)),
    )
    .map((event) => ({
      vendor: event.vendor,
      invoiceNumber: event.invoice_number,
      invoiceDate: event.date,
      amountCents: event.amount_cents ?? 0,
      approved: approved.has(name(event)),
    }))
    .sort((left, right) =>
      left.invoiceDate < right.invoiceDate
        ? 1
        : left.invoiceDate > right.invoiceDate
          ? -1
          : 0,
    );
}

/** A day in words, as the pages write it: "2026-06-30" is "Jun 30, 2026". */
export function dayInWords(day: string): string {
  const [year, month, date] = day.split("-").map(Number);
  const names = [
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
  return `${names[(month ?? 1) - 1]} ${date}, ${year}`;
}

/** The state of each of a vendor's rows of one kind on a day, by the same
 * rule: the row that stands of its group, and whether its day has passed
 * or comes soon. The rows are given as the page lists them: by group, and
 * in a group the row recorded last first. */
export function rowStates(
  rows: RecordLine[],
  group: (row: RecordLine) => string,
  on: string,
): { row: RecordLine; state: string }[] {
  const last = new Map<string, RecordLine>();
  for (const row of rows) {
    last.set(group(row), row);
  }
  const state = (row: RecordLine) => {
    if (last.get(group(row)) !== row) {
      return "Replaced";
    }
    const day = row.expires_on ?? "";
    if (day < on) {
      return "Expired";
    }
    return dayNumber(day) - dayNumber(on) <= SOON_DAYS
      ? "Expires within 30 days"
      : "In force";
  };
  const groups = [...new Set(rows.map(group))].sort();
  return groups.flatMap((name) =>
    rows
      .filter((row) => group(row) === name)
      .reverse()
      .map((row) => ({ row, state: state(row) })),
  );
}

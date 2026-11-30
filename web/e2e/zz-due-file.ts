// What is due, worked out from the world's own files and from nothing the
// product answers (docs/specs/w1-when-it-is-due.md, W1-38): the bills of
// `assoc-001` that wait when the files named `zz-…` run, each with its
// invoice day and the day thirty days after it. The `e2e` service sees the
// files the world was loaded and replayed from at /repo.
//
// Two earlier browser files change bills of that association:
// `bills.spec.ts` approves and pays the first invoice by `seq` that was
// open at the day the replay went through, and `invoice-inbox.spec.ts`
// approves a coding, which records one more bill, `DEMO-0001`, which is
// open. No bill of the world has a due day stored for it, so each is due
// by the default terms. The number of days is written out here: the
// setting of the product is not read, and a browser test that holds a page
// to these days fails when the two part.
import { readFileSync } from "node:fs";

const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";

/** The days from an invoice day to its due day for a bill nobody gave a
 * due day. */
export const TERMS_DAYS = 30;
/** How the pages write those terms for a day that is assumed. */
export const TERMS_WORDS = "Net 30, the default";

// The bill `web/e2e/invoice-inbox.spec.ts` recorded by approving the
// coding of its email: that file's number, the day of its hand-written
// email and its amount.
const FROM_THE_INBOX = {
  invoiceNumber: "DEMO-0001",
  invoiceDate: "2025-03-10",
  amountCents: 125_000,
};

type BillEvent = {
  type: string;
  seq: number;
  date: string;
  association: string;
  vendor: string;
  invoice_number: string;
  amount_cents?: number;
};

/** One bill that waits: to be approved, `open`, or to be paid,
 * `approved`. */
export type DueBill = {
  invoiceNumber: string;
  invoiceDate: string;
  /** The invoice day plus the default terms. */
  dueDate: string;
  amountCents: number;
  status: "open" | "approved";
};

export type Figure = { count: number; cents: number };

/** A day so many days after another, both written YYYY-MM-DD. The
 * calendar is the helper's own: the pages' arithmetic is not used. */
export function plusDays(day: string, days: number): string {
  const [year = 0, month = 1, date = 1] = day.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, date + days))
    .toISOString()
    .slice(0, 10);
}

/** A day in words, as the pages write it: "2025-03-04" is "Mar 4, 2025". */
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

/** Whole cents as the pages write them: "1,234.56", and "0.00" for zero. */
export function moneyText(cents: number): string {
  const digits = String(cents).padStart(3, "0");
  const whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${whole}.${digits.slice(-2)}`;
}

export function billsText(count: number): string {
  return count === 1 ? "1 bill" : `${count} bills`;
}

/** The latest day the association's events were replayed through. */
function replayedThrough(): string {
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

/**
 * The bills of `assoc-001` that wait when the files named `zz-…` run, by
 * due day, the earliest first, and two of one day in the order they were
 * recorded. To pay: the association's invoices that an approval dated by
 * the day the replay went through names and no payment dated by then. To
 * approve: those no approval names by then, less the first by `seq`,
 * which `bills.spec.ts` has approved and paid, and the one bill
 * `invoice-inbox.spec.ts` recorded, which is the newest. Dates are
 * written YYYY-MM-DD, so they compare as text.
 */
export function waitingBills(): DueBill[] {
  const through = replayedThrough();
  const events: BillEvent[] = readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8")
    .split("\n")
    // An event of the association has its key in the line.
    .filter((line) => line.includes(`"${ASSOCIATION_KEY}"`))
    .map((line) => JSON.parse(line))
    .filter(
      (event: BillEvent) =>
        event.association === ASSOCIATION_KEY && event.date <= through,
    );
  const name = (event: BillEvent) => `${event.vendor} ${event.invoice_number}`;
  const named = (type: string) =>
    new Set(events.filter((event) => event.type === type).map(name));
  const approved = named("vendor_bill_approved");
  const paid = named("vendor_payment_issued");
  const invoices = events
    .filter((event) => event.type === "vendor_invoice_received")
    .sort((left, right) => left.seq - right.seq);
  // The world's bills that were not paid by that day, in the order they
  // were recorded, which is the order of `seq`.
  const unpaid: DueBill[] = invoices
    .filter((invoice) => !paid.has(name(invoice)))
    .map((invoice) => ({
      invoiceNumber: invoice.invoice_number,
      invoiceDate: invoice.date,
      dueDate: plusDays(invoice.date, TERMS_DAYS),
      amountCents: invoice.amount_cents ?? 0,
      status: approved.has(name(invoice)) ? "approved" : "open",
    }));
  // The first open one of them is the one `bills.spec.ts` approved and
  // paid: it waits no longer.
  const paidSince = unpaid.findIndex((bill) => bill.status === "open");
  const recorded: DueBill[] = [
    ...unpaid.filter((_, place) => place !== paidSince),
    // The one of the inbox was recorded after them.
    {
      ...FROM_THE_INBOX,
      dueDate: plusDays(FROM_THE_INBOX.invoiceDate, TERMS_DAYS),
      status: "open",
    },
  ];
  // The sort keeps the order recorded for two of one day.
  return recorded.sort((left, right) =>
    left.dueDate < right.dueDate ? -1 : left.dueDate > right.dueDate ? 1 : 0,
  );
}

/** The bills of a list that are overdue on a day: those due before it. A
 * bill due on the day is not overdue. Every bill here waits. */
export function overdueOn(bills: readonly DueBill[], on: string): DueBill[] {
  return bills.filter((bill) => bill.dueDate < on);
}

/** How many the bills are and what they come to. */
export function figureOf(bills: readonly DueBill[]): Figure {
  return {
    count: bills.length,
    cents: bills.reduce((total, bill) => total + bill.amountCents, 0),
  };
}

/** The earliest due day among the bills of a status, or none. */
export function firstDue(
  bills: readonly DueBill[],
  status: DueBill["status"],
): string | undefined {
  return bills
    .filter((bill) => bill.status === status)
    .map((bill) => bill.dueDate)
    .sort()[0];
}

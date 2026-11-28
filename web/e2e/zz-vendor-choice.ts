// Which vendor the browser tests of the vendor's page open, and what its
// page should say (docs/specs/m3-3-vendor-page.md, VP-10). Both are worked
// out here from the files the world was loaded and replayed from, which
// the `e2e` service sees at /repo, and from nothing the product answers.
//
// After `make check` only `assoc-001` has books, through the day its
// replay went through. Two earlier browser files change bills there:
// `bills.spec.ts` approves and pays the first invoice by `seq` that was
// open at that day, and `invoice-inbox.spec.ts` records one more bill for
// the world's first vendor by key. The vendor chosen here is neither, so
// its figures are those of the events alone.
import { readFileSync } from "node:fs";

const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";

type WorldVendor = { key: string; name: string };

type VendorEvent = {
  type: string;
  seq: number;
  date: string;
  association: string;
  vendor: string;
  invoice_number: string;
  amount_cents?: number;
};

/** One invoice of the association with what became of it by that day. */
type Invoice = {
  vendor: string;
  seq: number;
  amountCents: number;
  invoiceDate: string;
  approved: boolean;
  /** The day it was paid, or null. */
  paidDate: string | null;
};

export type ChosenVendor = {
  key: string;
  name: string;
  /** The day the replay of `assoc-001` went through. */
  through: string;
  billCount: number;
  billedCents: number;
  paidCount: number;
  paidCents: number;
  approvedCount: number;
  openCount: number;
  waitingCents: number;
  /** The average of the days from invoice to payment, a half going up. */
  daysToPay: number;
  /** The vendor whose open bill `bills.spec.ts` approves and pays. */
  vendorOfFirstOpenInvoice: string;
  /** The vendor `invoice-inbox.spec.ts` records one more bill for. */
  firstVendorByKey: string;
};

function byKey(left: string, right: string): number {
  return left < right ? -1 : left > right ? 1 : 0;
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
 * The association's invoices dated on or before `through`, each with
 * whether an approval and which payment dated on or before `through`
 * names it. Dates are written YYYY-MM-DD, so they compare as text.
 */
function invoicesThrough(through: string): Invoice[] {
  const events: VendorEvent[] = readFileSync(
    `${WORLD_DIR}/events.jsonl`,
    "utf8",
  )
    .split("\n")
    // An event of the association has its key in the line.
    .filter((line) => line.includes(`"${ASSOCIATION_KEY}"`))
    .map((line) => JSON.parse(line))
    .filter(
      (event: VendorEvent) =>
        event.association === ASSOCIATION_KEY && event.date <= through,
    );
  const name = (event: VendorEvent) =>
    `${event.vendor} ${event.invoice_number}`;
  const approved = new Set(
    events.filter((event) => event.type === "vendor_bill_approved").map(name),
  );
  const paid = new Map(
    events
      .filter((event) => event.type === "vendor_payment_issued")
      .map((event) => [name(event), event.date]),
  );
  return events
    .filter((event) => event.type === "vendor_invoice_received")
    .map((event) => ({
      vendor: event.vendor,
      seq: event.seq,
      amountCents: event.amount_cents ?? 0,
      invoiceDate: event.date,
      approved: approved.has(name(event)),
      paidDate: paid.get(name(event)) ?? null,
    }));
}

/** The whole days from one day to a later one, both written YYYY-MM-DD. */
function daysBetween(from: string, to: string): number {
  const day = (text: string) => {
    const [year, month, date] = text.split("-").map(Number);
    return Date.UTC(year ?? 0, (month ?? 1) - 1, date ?? 1);
  };
  return Math.round((day(to) - day(from)) / 86_400_000);
}

/**
 * The vendor to open: the first by key that, at the day the replay of
 * `assoc-001` went through, has at least one paid bill there and at least
 * one that is approved and not paid. With it, the figures its page should
 * show, and the two vendors whose bills an earlier browser file changes.
 */
export function chooseVendor(): ChosenVendor {
  const world: { vendors: WorldVendor[] } = JSON.parse(
    readFileSync(`${WORLD_DIR}/world.json`, "utf8"),
  );
  const through = replayedThrough();
  const invoices = invoicesThrough(through);
  const keys = world.vendors.map((vendor) => vendor.key).sort(byKey);

  const isPaid = (invoice: Invoice) => invoice.paidDate !== null;
  const isApproved = (invoice: Invoice) =>
    invoice.approved && invoice.paidDate === null;
  const isOpen = (invoice: Invoice) =>
    !invoice.approved && invoice.paidDate === null;

  const key = keys.find((candidate) => {
    const own = invoices.filter((invoice) => invoice.vendor === candidate);
    return own.some(isPaid) && own.some(isApproved);
  });
  if (key === undefined) {
    throw new Error("no vendor has a paid and an approved bill by that day");
  }
  const own = invoices.filter((invoice) => invoice.vendor === key);
  const paid = own.filter(isPaid);
  const sum = (bills: Invoice[]) =>
    bills.reduce((total, invoice) => total + invoice.amountCents, 0);
  const days = paid.map((invoice) =>
    daysBetween(invoice.invoiceDate, invoice.paidDate ?? ""),
  );
  const firstOpen = invoices
    .filter(isOpen)
    .sort((left, right) => left.seq - right.seq)[0];
  if (firstOpen === undefined) {
    throw new Error("no invoice was open at that day");
  }
  return {
    key,
    name: world.vendors.find((vendor) => vendor.key === key)?.name ?? "",
    through,
    billCount: own.length,
    billedCents: sum(own),
    paidCount: paid.length,
    paidCents: sum(paid),
    approvedCount: own.filter(isApproved).length,
    openCount: own.filter(isOpen).length,
    waitingCents: sum(own.filter((invoice) => !isPaid(invoice))),
    // A half goes up: Math.round rounds a half towards the larger number.
    daysToPay: Math.round(
      days.reduce((total, count) => total + count, 0) / days.length,
    ),
    vendorOfFirstOpenInvoice: firstOpen.vendor,
    firstVendorByKey: keys[0] ?? "",
  };
}

/** Integer cents as the pages write them: "1,234.56", and "0.00" for zero. */
export function moneyText(cents: number): string {
  return (cents / 100).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

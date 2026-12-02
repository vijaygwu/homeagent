// A vendor's page with no vendor behind it: every request the page makes
// to /api/vendor-portal/ is answered here, by the test itself, with made-up
// values (docs/specs/m3-5-a-vendors-own-view.md, "The demo and the gate").
// Nothing is asked of the server about a vendor, and no command is issued.
// The photograph of the vendor's page and the small-window test both draw
// the page this way, as zz-portal-mock.ts draws an owner's home.
//
// The answers are written out here in the shapes `VendorPortalMeOut` and
// `VendorPortalInvoicePage` of web/src/api/schema.d.ts have: no browser
// file imports from `src`.
import type { Page } from "@playwright/test";

const COMPANY_ID = "01960000-0000-7000-8000-00000000000a";

/** The management company the made-up vendor works for. */
export const VENDOR_COMPANY_NAME = "Alder Management";
/** The made-up vendor whose page is drawn. */
export const VENDOR_NAME = "Quillfeather Grounds Care";

const ME = {
  vendor: { name: VENDOR_NAME },
  email: "billing@example.com",
  company: { id: COMPANY_ID, name: VENDOR_COMPANY_NAME },
};

// The two associations the vendor has invoices with.
const ALDER = "Alder Homeowners Association";
const BIRCHFIELD = "Birchfield Condominium Association";

/** How an invoice was paid, as the payment's row holds it: a check has a
 * number and no reference, a bank transfer a reference and no number. */
type Payment = {
  paid_date: string;
  method: "check" | "ach";
  check_number: number | null;
  reference: string | null;
};

/** One invoice, as an item of the reading. */
type Invoice = {
  association_name: string;
  invoice_number: string;
  invoice_date: string;
  amount_cents: number;
  status: "received" | "approved" | "paid";
  approved_on: string | null;
  payment: Payment | null;
};

// Eight invoices in the two associations, in the reading's own order: by
// the invoice's day, the later first, and of one day by the number, the
// later first. Two are received and wait for an approval, two are approved
// and not paid, and four are paid, two by a check with its number and two
// by a bank transfer with its reference. Every amount is made up, in whole
// cents.
const INVOICES: Invoice[] = [
  {
    association_name: ALDER,
    invoice_number: "INV-2041",
    invoice_date: "2025-03-18",
    amount_cents: 128000,
    status: "received",
    approved_on: null,
    payment: null,
  },
  {
    association_name: BIRCHFIELD,
    invoice_number: "INV-2040",
    invoice_date: "2025-03-18",
    amount_cents: 41550,
    status: "received",
    approved_on: null,
    payment: null,
  },
  {
    association_name: ALDER,
    invoice_number: "INV-2036",
    invoice_date: "2025-03-04",
    amount_cents: 246075,
    status: "approved",
    approved_on: "2025-03-11",
    payment: null,
  },
  {
    association_name: BIRCHFIELD,
    invoice_number: "INV-2031",
    invoice_date: "2025-02-20",
    amount_cents: 89000,
    status: "approved",
    approved_on: "2025-02-27",
    payment: null,
  },
  {
    association_name: ALDER,
    invoice_number: "INV-2027",
    invoice_date: "2025-02-06",
    amount_cents: 128000,
    status: "paid",
    approved_on: "2025-02-10",
    payment: {
      paid_date: "2025-02-21",
      method: "check",
      check_number: 1042,
      reference: null,
    },
  },
  {
    association_name: BIRCHFIELD,
    invoice_number: "INV-2019",
    invoice_date: "2025-01-22",
    amount_cents: 310520,
    status: "paid",
    approved_on: "2025-01-27",
    payment: {
      paid_date: "2025-02-07",
      method: "ach",
      check_number: null,
      reference: "ACH-000118",
    },
  },
  {
    association_name: ALDER,
    invoice_number: "INV-2012",
    invoice_date: "2025-01-09",
    amount_cents: 128000,
    status: "paid",
    approved_on: "2025-01-13",
    payment: {
      paid_date: "2025-01-24",
      method: "check",
      check_number: 1017,
      reference: null,
    },
  },
  {
    association_name: BIRCHFIELD,
    invoice_number: "INV-2003",
    invoice_date: "2024-12-12",
    amount_cents: 64235,
    status: "paid",
    approved_on: "2024-12-16",
    payment: {
      paid_date: "2025-01-03",
      method: "ach",
      check_number: null,
      reference: "ACH-000094",
    },
  },
];

// A page of the mock holds six invoices, whatever `limit` the page asks
// with: under All the first page ends with a cursor, so that the page
// offers "Load more", and the second page holds the last two.
const PAGE_LENGTH = 6;
const SECOND_PAGE = "the-second-page";

/** The invoices a choice holds: those that wait, those that are paid, or,
 * with no status asked, all. */
function invoicesOf(status: string | null): Invoice[] | null {
  if (status === null) {
    return INVOICES;
  }
  if (status === "waiting") {
    return INVOICES.filter((invoice) => invoice.status !== "paid");
  }
  if (status === "paid") {
    return INVOICES.filter((invoice) => invoice.status === "paid");
  }
  return null;
}

/** How many rows the page shows as it opens, under "Not paid", and under
 * All: as that choice opens, and once "Load more" was pressed. */
export const VENDOR_ROWS = {
  notPaid: Math.min(invoicesOf("waiting")?.length ?? 0, PAGE_LENGTH),
  firstOfAll: Math.min(INVOICES.length, PAGE_LENGTH),
  all: INVOICES.length,
};

/** A figure of the summary: how many invoices stand in a state and what
 * they come to, worked out here from the rows, so that no figure can stand
 * apart from what it adds up. */
function figureOf(status: Invoice["status"]): { count: number; cents: number } {
  const own = INVOICES.filter((invoice) => invoice.status === status);
  return {
    count: own.length,
    cents: own.reduce((sum, invoice) => sum + invoice.amount_cents, 0),
  };
}

/** The whole days from one day to a later one, both written YYYY-MM-DD. */
function daysBetween(from: string, to: string): number {
  const day = (text: string) => {
    const [year, month, date] = text.split("-").map(Number);
    return Date.UTC(year ?? 0, (month ?? 1) - 1, date ?? 1);
  };
  return Math.round((day(to) - day(from)) / 86_400_000);
}

/** The days from invoice to payment over the paid invoices, from their
 * sum and their number, a half going up, in whole numbers; null where
 * none is paid. */
function daysToPay(): number | null {
  const days = INVOICES.flatMap((invoice) =>
    invoice.payment === null
      ? []
      : [daysBetween(invoice.invoice_date, invoice.payment.paid_date)],
  );
  if (days.length === 0) {
    return null;
  }
  const sum = days.reduce((total, count) => total + count, 0);
  const twice = 2 * sum + days.length;
  return (twice - (twice % (2 * days.length))) / (2 * days.length);
}

/** The three figures, of all the vendor's invoices whatever the choice:
 * every page of the reading carries them. */
function summary() {
  return {
    received: figureOf("received"),
    approved: figureOf("approved"),
    paid: figureOf("paid"),
    days_to_pay: daysToPay(),
  };
}

/** A page of a choice: the first, or the one the mock's own cursor names.
 * Null for a status or a cursor the mock did not make. */
function pageOf(status: string | null, cursor: string | null) {
  const invoices = invoicesOf(status);
  if (invoices === null) {
    return null;
  }
  if (cursor === null) {
    return {
      summary: summary(),
      items: invoices.slice(0, PAGE_LENGTH),
      next_cursor: invoices.length > PAGE_LENGTH ? SECOND_PAGE : null,
    };
  }
  if (cursor === SECOND_PAGE && invoices.length > PAGE_LENGTH) {
    return {
      summary: summary(),
      items: invoices.slice(PAGE_LENGTH),
      next_cursor: null,
    };
  }
  return null;
}

/**
 * Answer every request to /api/vendor-portal/ on this page from the values
 * above. A request the page was not expected to make is answered 500,
 * which the page shows as a failure, so that it cannot pass unseen.
 */
export async function answerVendorPortal(page: Page): Promise<void> {
  await page.route("**/api/vendor-portal/**", async (route) => {
    const request = route.request();
    const address = new URL(request.url());
    const path = address.pathname;
    let body: unknown = null;
    if (request.method() === "GET" && path === "/api/vendor-portal/me") {
      body = ME;
    } else if (
      request.method() === "GET" &&
      path === "/api/vendor-portal/invoices"
    ) {
      body = pageOf(
        address.searchParams.get("status"),
        address.searchParams.get("cursor"),
      );
    }
    if (body === null) {
      await route.fulfill({
        status: 500,
        contentType: "application/json",
        body: JSON.stringify({ detail: "not answered by the test" }),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(body),
    });
  });
}

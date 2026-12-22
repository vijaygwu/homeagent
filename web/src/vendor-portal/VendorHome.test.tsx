// The vendor's one page (docs/specs/m3-5-a-vendors-own-view.md, "The
// vendor's screens" and criterion 14): what it draws for each answer of
// the invoices' reading, word for word, and what it asks. Requests are
// stubbed, with every answer written out here.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import { Root } from "../Root";
import { NOT_PAID, pillClass, STATES, VENDOR_INVOICE } from "../states";
import {
  json,
  noContent,
  renderAt,
  stubFetch,
  stubLocation,
} from "../test/helpers";
import type {
  VendorInvoice,
  VendorInvoicePage,
  VendorMe,
  VendorSummary,
} from "./client";
import { VENDOR_SESSION_KEY } from "./session";

// What the browser remembers is each test's own.
beforeEach(() => {
  window.localStorage.clear();
});

// Made up for these tests.
const VENDOR: VendorMe = {
  vendor: { name: "Birch Landscaping" },
  email: "billing@example.com",
  company: {
    id: "01960000-0000-7000-8000-00000000000a",
    name: "Alder Management",
  },
};

const CSRF = "GET /api/auth/csrf";
const ME = "GET /api/vendor-portal/me";
const INVOICES = "GET /api/vendor-portal/invoices";
const LOGOUT = "POST /api/vendor-portal/logout";

const HOME = "/vendor-portal";
const SIGN_IN = `/vendor-portal/signin/${VENDOR.company.id}`;
const REMEMBERED = "vendor-portal.company";

const LOADING = "Loading…";
const NOT_LOADED = "Could not load. Reload the page to try again.";
const NO_INVOICE = "No invoice is on record.";
const NONE_HERE = "No invoice here.";
const COLUMNS = [
  "Invoice",
  "For",
  "Invoice day",
  "Amount",
  "Status",
  "Approved",
  "Paid",
];

function count(invoices: number, cents: number) {
  return { count: invoices, cents };
}

/** The three figures of a vendor with no invoice, but for what is given. */
function summaryOf(changes: Partial<VendorSummary> = {}): VendorSummary {
  return {
    received: count(0, 0),
    approved: count(0, 0),
    paid: count(0, 0),
    days_to_pay: null,
    ...changes,
  };
}

/** An invoice that was received and nothing more, but for what is given. */
function invoice(changes: Partial<VendorInvoice> = {}): VendorInvoice {
  return {
    association_name: "Alder Association 1",
    invoice_number: "INV-1004",
    invoice_date: "2025-02-20",
    amount_cents: 125000,
    status: "received",
    approved_on: null,
    payment: null,
    ...changes,
  };
}

function pageOf(
  items: VendorInvoice[],
  summary: VendorSummary,
  next_cursor: string | null = null,
): VendorInvoicePage {
  return { summary, items, next_cursor };
}

// One invoice in each state, and one paid each way.
const RECEIVED = invoice();
const APPROVED = invoice({
  association_name: "Alder Association 2",
  invoice_number: "INV-1003",
  invoice_date: "2025-02-11",
  amount_cents: 48050,
  status: "approved",
  approved_on: "2025-02-14",
});
const BY_CHECK = invoice({
  invoice_number: "INV-1002",
  invoice_date: "2025-01-15",
  amount_cents: 230000,
  status: "paid",
  approved_on: "2025-01-20",
  payment: {
    paid_date: "2025-01-27",
    method: "check",
    check_number: 1042,
    reference: null,
  },
});
const BY_TRANSFER = invoice({
  association_name: "Alder Association 2",
  invoice_number: "INV-1001",
  invoice_date: "2025-01-06",
  amount_cents: 99,
  status: "paid",
  approved_on: "2025-01-08",
  payment: {
    paid_date: "2025-01-09",
    method: "ach",
    check_number: null,
    reference: "ACH-20250109-07",
  },
});
const FOUR = summaryOf({
  received: count(1, 125000),
  approved: count(1, 48050),
  paid: count(2, 230099),
  days_to_pay: 8,
});

// The four as the table writes them, cell by cell.
const RECEIVED_ROW = [
  "INV-1004",
  "Alder Association 1",
  "Feb 20, 2025",
  "1,250.00",
  "Received",
  "",
  "",
];
const APPROVED_ROW = [
  "INV-1003",
  "Alder Association 2",
  "Feb 11, 2025",
  "480.50",
  "Approved",
  "Feb 14, 2025",
  "",
];
const BY_CHECK_ROW = [
  "INV-1002",
  "Alder Association 1",
  "Jan 15, 2025",
  "2,300.00",
  "Paid",
  "Jan 20, 2025",
  "Jan 27, 2025 | Check 1042",
];
const BY_TRANSFER_ROW = [
  "INV-1001",
  "Alder Association 2",
  "Jan 6, 2025",
  "0.99",
  "Paid",
  "Jan 8, 2025",
  "Jan 9, 2025 | Bank transfer ACH-20250109-07",
];

/** Shows the address the router is at, so that a test can read it. */
function Where() {
  const { pathname, search, hash } = useLocation();
  return <output data-testid="where">{`${pathname}${search}${hash}`}</output>;
}

function where(): string {
  return screen.getByTestId("where").textContent ?? "";
}

/** The whole web app, as main.tsx mounts it, at an address. */
function renderRoot(path: string) {
  return renderAt(
    path,
    <>
      <Root />
      <Where />
    </>,
  );
}

/** A signed-in vendor, and what the invoices' reading answers. */
function signedIn(
  invoices: (request: Request) => Response | Promise<Response>,
  more: Record<string, (request: Request) => Response | Promise<Response>> = {},
) {
  return stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, VENDOR),
    [INVOICES]: invoices,
    ...more,
  });
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

/** The parts of `main` from the top, each by its element and its class. */
function partsOfMain(): string[] {
  return [...main().children].map(
    (part) =>
      `${part.tagName.toLowerCase()}${part.className ? `.${part.className}` : ""}`,
  );
}

/** The three figures, each as its lines from the top. */
function figures(): string[][] {
  const card = main().querySelector(".invoice-figures");
  if (!card) {
    throw new Error("the page holds no figures");
  }
  return [...card.querySelectorAll("dl > div")].map((figure) =>
    [...figure.children].map((line) => line.textContent ?? ""),
  );
}

/** A cell as text: the lines of a cell that holds more than one, with a
 * bar between them. */
function cellText(cell: HTMLElement): string {
  const lines = [...cell.children];
  return lines.length > 1
    ? lines.map((line) => line.textContent ?? "").join(" | ")
    : (cell.textContent ?? "");
}

/** The body rows of the table, cell by cell. */
function rows(): string[][] {
  const [, ...body] = within(main()).getAllByRole("row");
  return body.map((row) => within(row).getAllByRole("cell").map(cellText));
}

/** The choice of what the list shows. */
function choice(): HTMLElement {
  return within(main()).getByRole("navigation", { name: "Show" });
}

/** The words of the choice that is marked as the one in view. */
function chosen(): string[] {
  return within(choice())
    .getAllByRole("link")
    .filter((link) => link.getAttribute("aria-current") === "page")
    .map((link) => link.textContent ?? "");
}

/** The readings of the invoices that were asked, as "METHOD /path?query". */
function readings(seen: () => string[]): string[] {
  return seen().filter((call) => call.startsWith(INVOICES));
}

/** Long enough for a request that was going to be made to have been made. */
function settled(): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, 25);
  });
}

/** The files of the vendor's screens, read from the disk, tests among
 * them. The tests run in Node, whose types the screens do not have, so the
 * functions used are described here. Vitest runs in `web/`. */
type FileSystem = {
  readFileSync(path: string, encoding: "utf8"): string;
  readdirSync(path: string): string[];
};
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};

function filesOfTheScreens(): Map<string, string> {
  const files = node.process.getBuiltinModule("node:fs");
  const folder = `${node.process.cwd()}/src/vendor-portal`;
  return new Map(
    files
      .readdirSync(folder)
      .filter((name) => /\.tsx?$/.test(name))
      .sort()
      .map((name) => [name, files.readFileSync(`${folder}/${name}`, "utf8")]),
  );
}

/** A source without its comments. */
function code(source: string): string {
  return source.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
}

// protects=M3-5 criterion 14 and "The vendor's screens", 1 to 6: the page draws a received, an approved and a paid bill, a check and a bank transfer, each in its words, under the heading and the two lines, the three figures, the days line and the choice, and above the last line, in the order the spec lists them; a day is written in words and an amount with no sign; a state is a pill of the class the table of states gives it; a cell with nothing to show is empty; and the table stands in a card that scrolls;
// fails_when=a sentence of the page differs from the spec's by a letter, a part is missing or stands in another place, a column is missing or named otherwise, a day is drawn as stored or an amount with a sign, a transfer shows a check's number or a check a reference, a state's pill has another class or other words than the table's, the day of an approval or a payment is made up for a bill that has none, or the table stands outside a `div.table-card`;
// no_claim=the answer is written out here and is no server's: that the server sends these names is held by the server's tests against the generated schema. How the page looks, and that the card scrolls in a small window, is a browser file's and the photograph's.
test("the vendor's page draws a received, an approved and a paid bill, a check and a bank transfer, each in its words", async () => {
  stubLocation(HOME);
  const { seen } = signedIn(() =>
    json(200, pageOf([RECEIVED, APPROVED, BY_CHECK, BY_TRANSFER], FOUR)),
  );
  renderRoot(`${HOME}?show=all`);

  // The heading, and nothing else that is a heading.
  expect(
    await screen.findByRole("heading", { name: "Your invoices", level: 1 }),
  ).toBeTruthy();
  expect(screen.getAllByRole("heading")).toHaveLength(1);
  // From the top: the spec's list, 1 to 6.
  expect(partsOfMain()).toEqual([
    "h1",
    "p.invoice-company",
    "p.invoice-currency",
    "p.invoice-line",
    "div.invoice-figures",
    "p.invoice-days",
    "nav.invoice-choice",
    "div.table-card",
    "p.invoice-record",
  ]);
  const text = (selector: string) =>
    main().querySelector(selector)?.textContent;
  expect(text(".invoice-company")).toBe("With Alder Management.");
  expect(text(".invoice-currency")).toBe("Amounts in US dollars.");
  expect(figures()).toEqual([
    ["Received", "1 invoice", "1,250.00", "waiting for approval"],
    ["Approved", "1 invoice", "480.50", "not yet paid"],
    ["Paid", "2 invoices", "2,300.99"],
  ]);
  expect(text(".invoice-days")).toBe(
    "Paid 8 days after the invoice's day, on average.",
  );
  expect(
    within(choice())
      .getAllByRole("link")
      .map((link) => link.textContent),
  ).toEqual(["Not paid", "Paid", "All"]);
  expect(chosen()).toEqual(["All"]);
  expect(text(".invoice-record")).toBe(
    "This is what Alder Management holds on record. To ask about an invoice, write to them.",
  );

  // The table: its seven columns, and a row for each bill.
  const table = within(main()).getByRole("table");
  expect(
    within(table)
      .getAllByRole("columnheader")
      .map((cell) => cell.textContent),
  ).toEqual(COLUMNS);
  expect(rows()).toEqual([
    RECEIVED_ROW,
    APPROVED_ROW,
    BY_CHECK_ROW,
    BY_TRANSFER_ROW,
  ]);
  // It stands in a card that scrolls sideways (look rule 6).
  expect(table.parentElement?.tagName).toBe("DIV");
  expect(table.parentElement?.className).toBe("table-card");
  expect(table.parentElement?.parentElement).toBe(main());

  // A state is a pill of the class the table of states gives it, with the
  // table's words (look rule 5).
  const pills = [...table.querySelectorAll("tbody .pill")];
  expect(pills.map((pill) => [pill.className, pill.textContent])).toEqual([
    [pillClass(VENDOR_INVOICE.received), VENDOR_INVOICE.received.text],
    [pillClass(VENDOR_INVOICE.approved), VENDOR_INVOICE.approved.text],
    [pillClass(VENDOR_INVOICE.paid), VENDOR_INVOICE.paid.text],
    [pillClass(VENDOR_INVOICE.paid), VENDOR_INVOICE.paid.text],
  ]);
  expect(pills.map((pill) => pill.className)).toEqual([
    "pill blue",
    "pill blue",
    "pill green",
    "pill green",
  ]);
  // A pill holds its state and nothing else, and stands in the fifth cell.
  for (const pill of pills) {
    expect(pill.parentElement?.tagName).toBe("TD");
    expect(pill.parentElement?.children).toHaveLength(1);
    expect(pill.parentElement?.textContent).toBe(pill.textContent);
  }

  // A cell with nothing to show is empty: it holds no element and no text.
  const [, received, approved] = within(table).getAllByRole("row");
  const cellsOf = (row: HTMLElement | undefined) =>
    row ? within(row).getAllByRole("cell") : [];
  for (const cell of [
    cellsOf(received)[5],
    cellsOf(received)[6],
    cellsOf(approved)[6],
  ]) {
    expect(cell?.textContent).toBe("");
    expect(cell?.children).toHaveLength(0);
  }

  // No amount holds a sign: the currency is said once, in its line.
  expect(main().textContent).not.toContain("$");
  // Nothing more to load, and nothing said of an empty list.
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(screen.queryByText(NO_INVOICE)).toBeNull();
  expect(screen.queryByText(NONE_HERE)).toBeNull();
  // The page asked its one reading, once.
  expect(seen()).toEqual([CSRF, ME, `${INVOICES}?limit=50`]);

  // The three states stand in the one table, as `vendorInvoice`, and the
  // word for two of them beside it.
  expect(STATES.vendorInvoice).toBe(VENDOR_INVOICE);
  expect(VENDOR_INVOICE).toEqual({
    received: { text: "Received", colour: "blue" },
    approved: { text: "Approved", colour: "blue" },
    paid: { text: "Paid", colour: "green" },
  });
  expect(NOT_PAID).toBe("Not paid");
});

// protects=M3-5 criterion 14 and "The vendor's screens", 4: under the day it was paid a bill holds "Check" and the check's number, or "Bank transfer" and the transfer's reference, each read by the payment's own way; a payment that holds neither is the way alone; and the two lines stand in the cell of the day, the day first;
// fails_when=a transfer shows a check's number or a check a reference where an answer holds both, the word of one way stands for the other, a payment with no number or reference draws "null" or an empty line, or the way stands before the day or in a cell of its own;
// no_claim=an answer that holds both a number and a reference is made up here, to show that the way decides: a payment's row holds one of the two.
test("a payment is read by its own way: a check shows its number and a transfer its reference", async () => {
  const both = { check_number: 1042, reference: "ACH-20250109-07" };
  const neither = { check_number: null, reference: null };
  const paid = (number: string, payment: VendorInvoice["payment"]) =>
    invoice({
      invoice_number: number,
      status: "paid",
      approved_on: "2025-01-20",
      payment,
    });
  signedIn(() =>
    json(
      200,
      pageOf(
        [
          paid("INV-A", { paid_date: "2025-01-27", method: "check", ...both }),
          paid("INV-B", { paid_date: "2025-01-28", method: "ach", ...both }),
          paid("INV-C", {
            paid_date: "2025-01-29",
            method: "check",
            ...neither,
          }),
          paid("INV-D", { paid_date: "2025-01-30", method: "ach", ...neither }),
          paid("INV-E", {
            paid_date: "2025-01-31",
            method: "ach",
            check_number: null,
            reference: "",
          }),
        ],
        FOUR,
      ),
    ),
  );
  renderRoot("/vendor-portal?show=paid");
  await screen.findByRole("heading", { name: "Your invoices" });
  expect(rows().map((row) => row[6])).toEqual([
    "Jan 27, 2025 | Check 1042",
    "Jan 28, 2025 | Bank transfer ACH-20250109-07",
    "Jan 29, 2025 | Check",
    "Jan 30, 2025 | Bank transfer",
    "Jan 31, 2025 | Bank transfer",
  ]);
  expect(main().textContent).not.toContain("null");
  // The two lines of each cell: the day, and under it the way.
  const [, ...body] = within(main()).getAllByRole("row");
  for (const row of body) {
    const cell = within(row).getAllByRole("cell")[6];
    expect([...(cell?.children ?? [])].map((line) => line.className)).toEqual([
      "invoice-paid-day",
      "invoice-how",
    ]);
  }
});

// protects="The vendor's screens", 2: a count stands with its noun, "0 invoices", "1 invoice" and "3 invoices", each figure with its amount, a zero written out; and the days line stands only where a bill is paid, with "1 day" for one and "{n} days" for any other number, the server's own;
// fails_when=a count of one reads "1 invoices" or a count of none "0 invoice", a figure of nothing has an empty amount, the days line reads "1 days", is drawn for a vendor with no paid bill, or is missing for one with a paid bill;
// no_claim=the number of days is the server's and is not worked out here: that it is the staff's figure for the same vendor is a server test's.
test("a count has its noun, an amount of nothing is written out, and the days line stands only where a bill is paid", async () => {
  const cases: [VendorSummary, string[][], string | null][] = [
    [
      summaryOf({
        approved: count(1, 5000),
        paid: count(3, 900000),
        days_to_pay: 1,
      }),
      [
        ["Received", "0 invoices", "0.00", "waiting for approval"],
        ["Approved", "1 invoice", "50.00", "not yet paid"],
        ["Paid", "3 invoices", "9,000.00"],
      ],
      "Paid 1 day after the invoice's day, on average.",
    ],
    [
      summaryOf({
        received: count(3, 123456789),
        paid: count(1, 100),
        days_to_pay: 12,
      }),
      [
        ["Received", "3 invoices", "1,234,567.89", "waiting for approval"],
        ["Approved", "0 invoices", "0.00", "not yet paid"],
        ["Paid", "1 invoice", "1.00"],
      ],
      "Paid 12 days after the invoice's day, on average.",
    ],
    [
      summaryOf({ paid: count(2, 200), days_to_pay: 0 }),
      [
        ["Received", "0 invoices", "0.00", "waiting for approval"],
        ["Approved", "0 invoices", "0.00", "not yet paid"],
        ["Paid", "2 invoices", "2.00"],
      ],
      "Paid 0 days after the invoice's day, on average.",
    ],
    // No bill is paid: no days line at all.
    [
      summaryOf({ received: count(1, 125000), approved: count(1, 48050) }),
      [
        ["Received", "1 invoice", "1,250.00", "waiting for approval"],
        ["Approved", "1 invoice", "480.50", "not yet paid"],
        ["Paid", "0 invoices", "0.00"],
      ],
      null,
    ],
  ];
  for (const [summary, drawn, days] of cases) {
    signedIn(() => json(200, pageOf([RECEIVED], summary)));
    const view = renderRoot(HOME);
    await screen.findByRole("heading", { name: "Your invoices" });
    expect(figures()).toEqual(drawn);
    const line = main().querySelector(".invoice-days");
    expect(line?.textContent ?? null).toBe(days);
    expect(screen.queryAllByText(/after the invoice's day/)).toHaveLength(
      days === null ? 0 : 1,
    );
    view.unmount();
    queryClient.clear();
  }
});

// protects="The vendor's screens", 3: the page opens on "Not paid"; the choice is kept in the address, as no parameter for the first and as `?show=paid` and `?show=all`, and is read from it; and each choice asks its own reading: `status=waiting` for "Not paid", `status=paid` for "Paid" and no status for "All";
// fails_when=the page opens on "All" or on "Paid", "Not paid" asks with no status or "Paid" asks for the bills that wait, "All" sends a status, a choice leaves the address as it was or writes a parameter for the first, an address that names a choice is not read, or something that is no choice is taken for one;
// no_claim=the three answers are written out here by the status asked for: which bills the server selects under each is a server test's.
test("the choice is kept in the address and read from it, and each choice asks its own reading", async () => {
  stubLocation(HOME);
  const answer = (request: Request) => {
    const status = new URL(request.url).searchParams.get("status");
    if (status === "waiting") {
      return json(200, pageOf([RECEIVED, APPROVED], FOUR));
    }
    if (status === "paid") {
      return json(200, pageOf([BY_CHECK, BY_TRANSFER], FOUR));
    }
    return json(200, pageOf([RECEIVED, APPROVED, BY_CHECK, BY_TRANSFER], FOUR));
  };
  const { seen } = signedIn(answer);
  let view = renderRoot(HOME);

  // It opens on "Not paid", with no parameter, and asks for what waits.
  await vi.waitFor(() => expect(rows()).toEqual([RECEIVED_ROW, APPROVED_ROW]));
  expect(chosen()).toEqual(["Not paid"]);
  expect(where()).toBe(HOME);
  expect(readings(seen)).toEqual([`${INVOICES}?status=waiting&limit=50`]);
  // Each choice is a link to its own address.
  expect(
    within(choice())
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Not paid", "/vendor-portal"],
    ["Paid", "/vendor-portal?show=paid"],
    ["All", "/vendor-portal?show=all"],
  ]);

  // "Paid": in the address, and asked as `paid`.
  let asked = readings(seen).length;
  await userEvent.click(within(choice()).getByRole("link", { name: "Paid" }));
  await vi.waitFor(() =>
    expect(rows()).toEqual([BY_CHECK_ROW, BY_TRANSFER_ROW]),
  );
  expect(where()).toBe("/vendor-portal?show=paid");
  expect(chosen()).toEqual(["Paid"]);
  expect(readings(seen).slice(asked)).toEqual([
    `${INVOICES}?status=paid&limit=50`,
  ]);

  // "All": in the address, and asked with no status at all.
  asked = readings(seen).length;
  await userEvent.click(within(choice()).getByRole("link", { name: "All" }));
  await vi.waitFor(() =>
    expect(rows()).toEqual([
      RECEIVED_ROW,
      APPROVED_ROW,
      BY_CHECK_ROW,
      BY_TRANSFER_ROW,
    ]),
  );
  expect(where()).toBe("/vendor-portal?show=all");
  expect(chosen()).toEqual(["All"]);
  expect(readings(seen).slice(asked)).toEqual([`${INVOICES}?limit=50`]);
  expect(readings(seen).at(-1)).not.toContain("status");

  // Back to "Not paid": no parameter is left in the address, and whatever
  // is asked again is asked for what waits.
  asked = readings(seen).length;
  await userEvent.click(
    within(choice()).getByRole("link", { name: "Not paid" }),
  );
  await vi.waitFor(() => expect(rows()).toEqual([RECEIVED_ROW, APPROVED_ROW]));
  expect(where()).toBe(HOME);
  expect(chosen()).toEqual(["Not paid"]);
  await settled();
  for (const reading of readings(seen).slice(asked)) {
    expect(reading).toBe(`${INVOICES}?status=waiting&limit=50`);
  }
  view.unmount();
  queryClient.clear();

  // An address that names a choice is read; one that names none, or
  // something that is no choice, shows what is not paid.
  const opened: [string, string, string, string[][]][] = [
    [
      "/vendor-portal?show=paid",
      "Paid",
      `${INVOICES}?status=paid&limit=50`,
      [BY_CHECK_ROW, BY_TRANSFER_ROW],
    ],
    [
      "/vendor-portal?show=all",
      "All",
      `${INVOICES}?limit=50`,
      [RECEIVED_ROW, APPROVED_ROW, BY_CHECK_ROW, BY_TRANSFER_ROW],
    ],
    [
      "/vendor-portal?show=nonsense",
      "Not paid",
      `${INVOICES}?status=waiting&limit=50`,
      [RECEIVED_ROW, APPROVED_ROW],
    ],
    [
      "/vendor-portal?show=",
      "Not paid",
      `${INVOICES}?status=waiting&limit=50`,
      [RECEIVED_ROW, APPROVED_ROW],
    ],
    [
      "/vendor-portal?show=PAID",
      "Not paid",
      `${INVOICES}?status=waiting&limit=50`,
      [RECEIVED_ROW, APPROVED_ROW],
    ],
  ];
  for (const [path, marked, reading, drawn] of opened) {
    const stub = signedIn(answer);
    view = renderRoot(path);
    await vi.waitFor(() => expect(rows(), path).toEqual(drawn));
    expect(chosen(), path).toEqual([marked]);
    expect(where(), path).toBe(path);
    expect(readings(stub.seen), path).toEqual([reading]);
    view.unmount();
    queryClient.clear();
  }
});

// protects="The vendor's screens", 3 and 5: while another choice's reading is on its way the figures and the choice stay where they are, the choice just made is the one marked, and no row of the choice before is drawn under it: the wait's text stands in the table's place;
// fails_when=the rows of "Not paid" are drawn under "Paid" until the answer comes, the figures or the choice leave the page while it waits, or the wait is not said;
// no_claim=one order of two choices; the figures are the vendor's whatever the choice, which a server test holds.
test("while another choice loads, the figures and the choice stay and the rows of the choice before are not drawn", async () => {
  let answerPaid: ((response: Response) => void) | undefined;
  signedIn((request) =>
    new URL(request.url).searchParams.get("status") === "paid"
      ? new Promise<Response>((resolve) => {
          answerPaid = resolve;
        })
      : json(200, pageOf([RECEIVED], FOUR, "after-one")),
  );
  renderRoot(HOME);
  await vi.waitFor(() => expect(rows()).toEqual([RECEIVED_ROW]));
  const before = figures();

  await userEvent.click(within(choice()).getByRole("link", { name: "Paid" }));
  await vi.waitFor(() => expect(answerPaid).toBeDefined());
  // The answer has not come: the figures and the choice are there, the
  // new choice is marked, and the table's place says that it is loading.
  expect(figures()).toEqual(before);
  expect(chosen()).toEqual(["Paid"]);
  expect(within(main()).queryByRole("table")).toBeNull();
  expect(within(main()).getByText(LOADING)).toBeTruthy();
  expect(screen.queryByText("INV-1004")).toBeNull();
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(partsOfMain()).toEqual([
    "h1",
    "p.invoice-company",
    "p.invoice-currency",
    "p.invoice-line",
    "div.invoice-figures",
    "p.invoice-days",
    "nav.invoice-choice",
    "p.status",
    "p.invoice-record",
  ]);

  answerPaid?.(json(200, pageOf([BY_CHECK], FOUR)));
  await vi.waitFor(() => expect(rows()).toEqual([BY_CHECK_ROW]));
  expect(within(main()).queryByText(LOADING)).toBeNull();
});

// protects="The vendor's screens", 5, and "The invoices' reading": "Load more" stands while a cursor stands and sends the cursor the page was given, under the choice in view; the next page's rows are added under the rows already drawn; and the figures are those of the latest page the page was sent;
// fails_when=the button is drawn with no cursor or missing with one, it asks without the cursor, with another one or without the choice's status, the next page takes the place of the rows drawn or stands above them, or the figures of the first page stay after a later page brought others;
// no_claim=two pages written out here; that the second page begins where the first ended is a server test's.
test("Load more sends the cursor it was given, adds the rows under those drawn, and the page draws the latest summary", async () => {
  const first = summaryOf({
    received: count(2, 173050),
    paid: count(1, 230000),
    days_to_pay: 12,
  });
  // Between the two pages the first bill was approved and the last paid.
  const second = summaryOf({
    received: count(1, 48050),
    approved: count(1, 125000),
    paid: count(2, 230099),
    days_to_pay: 8,
  });
  const { seen } = signedIn((request) =>
    new URL(request.url).searchParams.get("cursor") === "after-two"
      ? json(200, pageOf([BY_TRANSFER], second))
      : json(200, pageOf([RECEIVED, APPROVED], first, "after-two")),
  );
  renderRoot(HOME);

  await vi.waitFor(() => expect(rows()).toEqual([RECEIVED_ROW, APPROVED_ROW]));
  expect(figures()).toEqual([
    ["Received", "2 invoices", "1,730.50", "waiting for approval"],
    ["Approved", "0 invoices", "0.00", "not yet paid"],
    ["Paid", "1 invoice", "2,300.00"],
  ]);
  expect(main().querySelector(".invoice-days")?.textContent).toBe(
    "Paid 12 days after the invoice's day, on average.",
  );
  // The button stands under the table's card and above the last line.
  expect(partsOfMain().slice(-3)).toEqual([
    "div.table-card",
    "button.load-more",
    "p.invoice-record",
  ]);

  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  // The next page is added under the rows already drawn.
  await vi.waitFor(() =>
    expect(rows()).toEqual([RECEIVED_ROW, APPROVED_ROW, BY_TRANSFER_ROW]),
  );
  // It was asked with the cursor the first page gave, under the choice.
  expect(readings(seen)).toEqual([
    `${INVOICES}?status=waiting&limit=50`,
    `${INVOICES}?status=waiting&limit=50&cursor=after-two`,
  ]);
  // The figures are the latest the page was sent.
  expect(figures()).toEqual([
    ["Received", "1 invoice", "480.50", "waiting for approval"],
    ["Approved", "1 invoice", "1,250.00", "not yet paid"],
    ["Paid", "2 invoices", "2,300.99"],
  ]);
  expect(main().querySelector(".invoice-days")?.textContent).toBe(
    "Paid 8 days after the invoice's day, on average.",
  );
  // No cursor stands any more: nothing more to load.
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
});

// protects=M3-5 criterion 14 and "The vendor's screens", 5: a vendor with no invoice at all reads "No invoice is on record." under every choice, and a vendor with invoices reads "No invoice here." under a choice that holds none; either stands in the table's one row, under its headings, with the figures and the choice above it;
// fails_when=one sentence is drawn for the other, differs from the spec's by a letter, is drawn beside a row, or the table, the figures or the choice are missing for an empty list;
// no_claim=which sentence stands is decided by the three counts of the summary the page was sent, as written out here.
test("no invoice at all, and none under a choice, are each said in their words", async () => {
  const cases: [string, VendorSummary, string, string][] = [
    [HOME, summaryOf(), NO_INVOICE, "Not paid"],
    ["/vendor-portal?show=paid", summaryOf(), NO_INVOICE, "Paid"],
    ["/vendor-portal?show=all", summaryOf(), NO_INVOICE, "All"],
    // The vendor has bills, and none of them under this choice.
    [
      "/vendor-portal?show=paid",
      summaryOf({ received: count(1, 125000) }),
      NONE_HERE,
      "Paid",
    ],
    [
      HOME,
      summaryOf({ paid: count(2, 230099), days_to_pay: 8 }),
      NONE_HERE,
      "Not paid",
    ],
    [
      "/vendor-portal?show=all",
      summaryOf({ approved: count(1, 1) }),
      NONE_HERE,
      "All",
    ],
  ];
  for (const [path, summary, sentence, marked] of cases) {
    signedIn(() => json(200, pageOf([], summary)));
    const view = renderRoot(path);
    await screen.findByRole("heading", { name: "Your invoices" });
    // The table keeps its headings and holds the one row.
    expect(
      within(main())
        .getAllByRole("columnheader")
        .map((cell) => cell.textContent),
      path,
    ).toEqual(COLUMNS);
    expect(rows(), path).toEqual([[sentence]]);
    expect(screen.queryAllByText(NO_INVOICE), path).toHaveLength(
      sentence === NO_INVOICE ? 1 : 0,
    );
    expect(screen.queryAllByText(NONE_HERE), path).toHaveLength(
      sentence === NONE_HERE ? 1 : 0,
    );
    // The figures and the choice stand above it.
    expect(figures(), path).toHaveLength(3);
    expect(chosen(), path).toEqual([marked]);
    expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
    view.unmount();
    queryClient.clear();
  }
});

// protects=M3-5 criterion 14: a wait and a failure are each said in the portal's two texts, in the place of what the page reads; an answer of 500 with "figure too large" is drawn as the failure and never as money; and a failure of a later page leaves the rows drawn and says so under them;
// fails_when=the page is empty or draws a table while it waits, a 500, a 422 or a request that got no answer draws anything but the failure's text, the failure of "Load more" takes the rows away, or the app's own wait and failure, before it knows who is signed in, are not said;
// no_claim=the texts are the vendor portal's own two, written out here; a failure does not lead away from the page.
test("a wait and a failure are said in the portal's two texts, and a 500 is drawn as the failure", async () => {
  // Who is signed in is still being asked.
  let answerMe: ((response: Response) => void) | undefined;
  let answerInvoices: ((response: Response) => void) | undefined;
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () =>
      new Promise<Response>((resolve) => {
        answerMe = resolve;
      }),
    [INVOICES]: () =>
      new Promise<Response>((resolve) => {
        answerInvoices = resolve;
      }),
  });
  let view = renderRoot(HOME);
  expect(screen.getByText(LOADING)).toBeTruthy();
  expect(screen.queryByRole("main")).toBeNull();
  await vi.waitFor(() => expect(answerMe).toBeDefined());
  answerMe?.(json(200, VENDOR));
  // Signed in, and the invoices are still on their way: the header, and
  // the wait's text as all that `main` holds.
  expect(await screen.findByText("Birch Landscaping")).toBeTruthy();
  await vi.waitFor(() => expect(answerInvoices).toBeDefined());
  expect(main().textContent).toBe(LOADING);
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  answerInvoices?.(json(200, pageOf([RECEIVED], FOUR)));
  await vi.waitFor(() => expect(rows()).toEqual([RECEIVED_ROW]));
  expect(screen.queryByText(LOADING)).toBeNull();
  view.unmount();
  queryClient.clear();

  // Who is signed in could not be asked.
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(500, { detail: "Server error" }),
  });
  view = renderRoot(HOME);
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(where()).toBe(HOME);
  view.unmount();
  queryClient.clear();

  // The reading failed: the failure's text stands in the place of the
  // page, under the header, whatever the answer was.
  const failures: (() => Response)[] = [
    () => json(500, { detail: "figure too large" }),
    () => json(500, { detail: "Server error" }),
    () => json(422, { detail: [] }),
    () => json(403, { detail: "Forbidden" }),
    () => {
      throw new TypeError("Failed to fetch");
    },
  ];
  for (const failure of failures) {
    const assign = stubLocation(HOME);
    signedIn(failure);
    view = renderRoot(HOME);
    expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
    expect(main().textContent).toBe(NOT_LOADED);
    expect(screen.getByText("Birch Landscaping")).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.queryAllByRole("heading")).toHaveLength(0);
    // Nothing of a figure is drawn as money.
    expect(main().querySelector(".invoice-figures")).toBeNull();
    // A failure leaves the vendor where they are, signed in.
    expect(where()).toBe(HOME);
    expect(queryClient.getQueryData(VENDOR_SESSION_KEY)).toEqual(VENDOR);
    expect(assign).not.toHaveBeenCalled();
    view.unmount();
    queryClient.clear();
  }

  // A later page failed: the rows drawn stay, and the failure is said
  // under them.
  signedIn((request) =>
    new URL(request.url).searchParams.get("cursor") === "after-one"
      ? json(500, { detail: "figure too large" })
      : json(200, pageOf([RECEIVED], FOUR, "after-one")),
  );
  renderRoot(HOME);
  await vi.waitFor(() => expect(rows()).toEqual([RECEIVED_ROW]));
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(rows()).toEqual([RECEIVED_ROW]);
  expect(figures()).toHaveLength(3);
  expect(where()).toBe(HOME);
});

// protects=M3-5 criterion 14 and "A 401 from any reading leaves for the sign-in": when the invoices' reading answers 401, on the first page, under a choice or on a later page, the vendor is led to the sign-in address of the company the browser remembers, the vendor portal's own, with nothing of the vendor left on the page or in what the app holds; and never to the staff's sign-in or the owner's;
// fails_when=a 401 is drawn as a failure and the vendor stays on the page, the session is still held, the vendor is sent to `/signin` or to `/portal/signin`, the staff's `GET /api/me` or the owner's `GET /api/portal/me` is asked, or the browser's location is set by the staff client's rule;
// no_claim=the 401 is a stub's: that the server answers it once a login is turned off is a server test's and the browser file's.
test("a 401 from the reading leaves for the vendor's own sign-in, and is never drawn as a failure", async () => {
  const signedOut = () => json(401, { detail: "Unauthorized" });
  const landed = async (landing: string, withForm: boolean) => {
    expect(
      await screen.findByRole("heading", { name: "Sign in" }),
    ).toBeTruthy();
    expect(where()).toBe(landing);
    expect(screen.queryByLabelText("Email") !== null).toBe(withForm);
    // Nothing of the vendor is left, and no failure is said.
    expect(screen.queryByText("Birch Landscaping")).toBeNull();
    expect(screen.queryByText(NOT_LOADED)).toBeNull();
    expect(screen.queryByRole("table")).toBeNull();
    expect(queryClient.getQueryData(VENDOR_SESSION_KEY)).toBeNull();
  };
  const neverElsewhere = (seen: () => string[], assign: unknown) => {
    expect(
      seen().filter(
        (call) =>
          call.startsWith("GET /api/me") || call.includes("/api/portal/"),
      ),
    ).toEqual([]);
    expect(assign).not.toHaveBeenCalled();
  };

  // The first page answers 401, under each choice: to the company's own
  // sign-in address, which the browser remembers.
  for (const path of [
    HOME,
    "/vendor-portal?show=paid",
    "/vendor-portal?show=all",
  ]) {
    window.localStorage.setItem(REMEMBERED, VENDOR.company.id);
    const assign = stubLocation(HOME);
    const { seen } = signedIn(signedOut);
    const view = renderRoot(path);
    await landed(SIGN_IN, true);
    neverElsewhere(seen, assign);
    view.unmount();
    queryClient.clear();
  }

  // With no company remembered: to the page that says to use the address
  // the management company gave.
  window.localStorage.clear();
  let assign = stubLocation(HOME);
  let stub = signedIn(signedOut);
  let view = renderRoot(HOME);
  await landed("/vendor-portal/signin", false);
  neverElsewhere(stub.seen, assign);
  view.unmount();
  queryClient.clear();

  // A later page answers 401: the same.
  window.localStorage.setItem(REMEMBERED, VENDOR.company.id);
  assign = stubLocation(HOME);
  stub = signedIn((request) =>
    new URL(request.url).searchParams.get("cursor") === "after-one"
      ? signedOut()
      : json(200, pageOf([RECEIVED], FOUR, "after-one")),
  );
  view = renderRoot(HOME);
  await vi.waitFor(() => expect(rows()).toEqual([RECEIVED_ROW]));
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  await landed(SIGN_IN, true);
  neverElsewhere(stub.seen, assign);
  view.unmount();
  queryClient.clear();

  // Another choice answers 401: the same.
  assign = stubLocation(HOME);
  stub = signedIn((request) =>
    new URL(request.url).searchParams.get("status") === "paid"
      ? signedOut()
      : json(200, pageOf([RECEIVED], FOUR)),
  );
  view = renderRoot(HOME);
  await vi.waitFor(() => expect(rows()).toEqual([RECEIVED_ROW]));
  await userEvent.click(within(choice()).getByRole("link", { name: "Paid" }));
  await landed(SIGN_IN, true);
  neverElsewhere(stub.seen, assign);
});

// protects="The vendor's screens": the page stands under a header with the management company's name, the vendor's name and "Sign out", in that order and nothing else; and "Sign out" sends the vendor portal's logout and leaves for the sign-in address of the company the browser remembers;
// fails_when=the header lacks one of the three or holds a fourth thing, the vendor's email address among it, "Sign out" sends no logout or the owner's or the staff's, or the vendor stays on the page or is sent to another sign-in;
// no_claim=the logout is a stub's: that it ends the session is a server test's.
test("the header holds the company's name, the vendor's name and Sign out, which sends the logout and leaves for the sign-in", async () => {
  window.localStorage.setItem(REMEMBERED, VENDOR.company.id);
  const assign = stubLocation(HOME);
  const { seen } = signedIn(() => json(200, pageOf([RECEIVED], FOUR)), {
    [LOGOUT]: () => noContent(),
  });
  renderRoot(HOME);
  await vi.waitFor(() => expect(rows()).toEqual([RECEIVED_ROW]));

  const header = screen.getByRole("banner");
  expect(header.className).toBe("app-header top");
  expect([...header.children].map((part) => part.textContent)).toEqual([
    "Alder Management",
    "Birch Landscaping",
    "Sign out",
  ]);
  expect(header.textContent).not.toContain(VENDOR.email);
  // The header stands before the page, in the element the app is drawn in.
  expect(header.nextElementSibling).toBe(main());
  expect(header.parentElement?.className).toBe("vendor-portal");

  await userEvent.click(
    within(header).getByRole("button", { name: "Sign out" }),
  );
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);
  expect(seen().filter((call) => call.startsWith("POST"))).toEqual([LOGOUT]);
  expect(screen.queryByText("Birch Landscaping")).toBeNull();
  expect(queryClient.getQueryData(VENDOR_SESSION_KEY)).toBeNull();
  // Signing out forgets the vendor, not the company's address.
  expect(window.localStorage.getItem(REMEMBERED)).toBe(VENDOR.company.id);
  expect(assign).not.toHaveBeenCalled();
});

// The two ways a page can set a text as HTML, by their names: React's
// property for it and the element's own. Each is written in pieces, so
// that this file, which is read with the others, holds neither.
const SETS_HTML = [
  ["dangerously", "Set", "Inner", "HTML"].join(""),
  ["inner", "HTML"].join(""),
];

// protects="Nothing the server sends is set as HTML": a name, a number, a state and a reference with markup in them are drawn as the characters they are, in the header, in the lines and in the table, and make no element; a state the table of states does not hold is drawn as it came, on the quiet pill; an amount of nothing is written out in a row; and no file of the vendor's screens holds either way of setting a text as HTML;
// fails_when=a `<b>`, an `<i>`, an `<img>` or a `<script>` of an answer becomes an element of the page, a text is cut or changed, a state the page does not know breaks the page or is drawn in a colour that says who must act, a row's amount of nothing is an empty cell, or a file of `web/src/vendor-portal/` names React's property that sets HTML or an element's own, in code, in a comment or in a test;
// no_claim=the files are read as text: a text set as HTML by another way, as through a `ref` and a method under another name, would not be seen there, and the drawn page above is what holds it. The server sends no state but the three.
test("what the server sends is drawn as text and never set as HTML", async () => {
  const markedUp: VendorMe = {
    ...VENDOR,
    vendor: { name: "<i>Birch</i> & Sons" },
    company: { ...VENDOR.company, name: "Alder <b>Management</b>" },
  };
  const number = "<script>alert(1)</script>";
  const association = '<img src="x" onerror="alert(1)">';
  const reference = "<a href='/signin'>ACH</a>";
  // No state of the three: the page is typed for the three alone.
  const state: string = "<u>paid</u>";
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, markedUp),
    [INVOICES]: () =>
      json(
        200,
        pageOf(
          [
            {
              ...BY_TRANSFER,
              association_name: association,
              invoice_number: number,
              amount_cents: 0,
              status: state as VendorInvoice["status"],
              payment: {
                paid_date: "2025-01-09",
                method: "ach",
                check_number: 777,
                reference,
              },
            },
          ],
          FOUR,
        ),
      ),
  });
  renderRoot("/vendor-portal?show=all");
  await screen.findByRole("heading", { name: "Your invoices" });

  // Each text is drawn as the characters it is. A transfer shows its
  // reference, and never a check's number, also where an answer held one.
  expect(rows()).toEqual([
    [
      number,
      association,
      "Jan 6, 2025",
      "0.00",
      state,
      "Jan 8, 2025",
      `Jan 9, 2025 | Bank transfer ${reference}`,
    ],
  ]);
  expect(main().textContent).not.toContain("777");
  const header = screen.getByRole("banner");
  expect([...header.children].map((part) => part.textContent)).toEqual([
    "Alder <b>Management</b>",
    "<i>Birch</i> & Sons",
    "Sign out",
  ]);
  expect(main().querySelector(".invoice-company")?.textContent).toBe(
    "With Alder <b>Management</b>.",
  );
  expect(main().querySelector(".invoice-record")?.textContent).toBe(
    "This is what Alder <b>Management</b> holds on record. To ask about an invoice, write to them.",
  );
  // None of them made an element: the only links are the one to the form
  // and the three choices.
  expect(document.querySelectorAll("b, i, u, img, script")).toHaveLength(0);
  expect(main().querySelectorAll("a")).toHaveLength(4);
  expect(header.querySelectorAll("a")).toHaveLength(0);
  // A state the table does not hold stands on the quiet pill.
  const pill = main().querySelector("tbody .pill");
  expect(pill?.className).toBe("pill grey");
  expect(pill?.textContent).toBe(state);

  // No file of the vendor's screens holds a way to set a text as HTML.
  const every = filesOfTheScreens();
  expect(every.size).toBeGreaterThanOrEqual(11);
  for (const [name, source] of every) {
    for (const way of SETS_HTML) {
      expect(source.includes(way), `${name} holds ${way}`).toBe(false);
    }
  }
  // The scan sees what it looks for.
  expect(SETS_HTML).toHaveLength(2);
  expect(
    `<td ${SETS_HTML[0]}={{ __html: item.association_name }} />`.includes(
      SETS_HTML[0] ?? "",
    ),
  ).toBe(true);
  expect(`cell.${SETS_HTML[1]} = name;`.includes(SETS_HTML[1] ?? "")).toBe(
    true,
  );
});

// The folder of the owner's portal as a file of the vendor's would name
// it, written in pieces so that this file names no such path.
const OWNERS_FOLDER = ["..", "portal"].join("/");

/** The modules a source names: what stands in quotation marks after
 * `from`, after `import` and inside `import(`. */
function modulesNamed(source: string): string[] {
  return [
    ...source.matchAll(/\b(?:from|import)\s*\(?\s*["'`]([^"'`\n]+)["'`]/g),
  ].map(([, name]) => name ?? "");
}

/** Whether a module's path leads into the owner's portal: a folder named
 * `portal`, and no folder whose name only holds those letters. */
function isOfTheOwnersPortal(name: string): boolean {
  return /(^|\/)portal(\/|$)/.test(name);
}

// protects="What is a sibling of what" and the holding's second point: nothing under `web/src/vendor-portal/` imports a file of `web/src/portal/`: each sibling is written as the vendor's own; the folder holds the eleven files the owner's has a sibling for and the five files of tests, no two of which differ only in the case of their names; and the page takes a state's words and its class from the table of states, a day from `dayInWords` and an amount from `amountText`, and writes none itself;
// fails_when=a file of the vendor's screens, a test among them, imports a file of the owner's portal, by any path that leads into a folder named `portal`; a file is missing, or one is added and this list is not brought to it; two names differ only in case; a file writes "Not paid", "Received", "Approved" or "Paid" as a text of its own, or the class of a pill of a colour; or the page writes an amount with `formatCents`, which leaves a zero empty, or a day as stored;
// no_claim=the sources are read as text: a path put together from parts, or a word put together another way, would not be seen. That the two portals share nothing at run time is not claimed: both use the shared client's `csrfToken`, the generated types and the helpers every page uses.
test("no file of the vendor's screens imports the owner's portal, and the page takes its words from the table of states", () => {
  const every = filesOfTheScreens();
  expect([...every.keys()]).toEqual([
    "SignOut.test.tsx",
    "VendorActivate.tsx",
    "VendorHeader.tsx",
    "VendorHome.test.tsx",
    "VendorHome.tsx",
    "VendorPortalApp.test.tsx",
    "VendorPortalApp.tsx",
    "VendorSend.test.tsx",
    "VendorSend.tsx",
    "VendorSignIn.tsx",
    "client.ts",
    "company.ts",
    "session.ts",
    "tabs.test.tsx",
    "tabs.ts",
    "texts.ts",
  ]);
  // No two differ only in the case of their names (monthly list rule 8).
  expect(
    new Set([...every.keys()].map((name) => name.toLowerCase())).size,
  ).toBe(every.size);

  // No import of the owner's portal, in any file.
  for (const [name, source] of every) {
    expect(modulesNamed(source).filter(isOfTheOwnersPortal), name).toEqual([]);
  }
  // The scan reads the modules a file names: the app's, and the page's.
  const app = modulesNamed(every.get("VendorPortalApp.tsx") ?? "");
  for (const name of ["react-router", "./VendorHome", "./company"]) {
    expect(app).toContain(name);
  }
  expect(modulesNamed(every.get("VendorHome.tsx") ?? "")).toContain(
    "../pages/packetText",
  );
  // The scan sees what it looks for.
  for (const [line, found] of [
    [`import { signInPath } from "${OWNERS_FOLDER}/company";`, true],
    [`import { FAILED } from '${OWNERS_FOLDER}/texts';`, true],
    [`const texts = await import("${OWNERS_FOLDER}/texts");`, true],
    [`import { PortalHeader } from "../${OWNERS_FOLDER}/PortalHeader";`, true],
    [`export * from "${OWNERS_FOLDER}";`, true],
    ['import { signInPath } from "./company";', false],
    ['import { amountText } from "../pages/packetText";', false],
    [
      'import { VendorPortalApp } from "./vendor-portal/VendorPortalApp";',
      false,
    ],
    ['import { Root } from "../Root";', false],
  ] as const) {
    expect(modulesNamed(line).some(isOfTheOwnersPortal), line).toBe(found);
  }

  // The page's own sources, tests aside, without their comments.
  const pages = [...every]
    .filter(([name]) => !name.includes(".test."))
    .map(([name, source]): [string, string] => [name, code(source)]);
  expect(pages).toHaveLength(11);
  // None writes a state's words, between quotation marks or between two
  // tags, or the class of a pill of a colour (look rule 5).
  const words =
    /["'`](Not paid|Received|Approved|Paid)["'`]|>\s*(Not paid|Received|Approved|Paid)\s*</;
  const pillOfAColour = /pill (blue|green|amber|grey|red)\b/;
  for (const [name, source] of pages) {
    expect(words.test(source), `${name} writes a state's words`).toBe(false);
    expect(pillOfAColour.test(source), `${name} writes a pill's class`).toBe(
      false,
    );
  }
  expect(words.test('<th scope="col">Paid</th>')).toBe(true);
  expect(words.test('waiting: "Not paid",')).toBe(true);
  expect(words.test('type Show = "waiting" | "paid" | "all";')).toBe(false);
  expect(pillOfAColour.test('<span className="pill blue">')).toBe(true);
  // The page asks the table of states, the days' file and the amounts'.
  const page = code(every.get("VendorHome.tsx") ?? "");
  for (const name of [
    "NOT_PAID",
    "VENDOR_INVOICE",
    "pillClass",
    "dayInWords",
    "amountText",
  ]) {
    expect(page, name).toMatch(new RegExp(`\\b${name}\\b`));
  }
  for (const [name, source] of pages) {
    expect(source, name).not.toMatch(/\bformatCents\b/);
  }
});

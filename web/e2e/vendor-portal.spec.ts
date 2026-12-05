import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import {
  type Browser,
  expect,
  type Locator,
  type Page,
  test,
} from "@playwright/test";
import { chooseVendor } from "./zz-vendor-choice";

// A vendor's own view of its invoices, through the whole app and against
// the real server (docs/specs/m3-5-a-vendors-own-view.md, "The demo and
// the gate", criterion 16), in the synthetic company at full scale for
// seed 1, after scripts/check_month_close.sh has replayed the events of
// `assoc-001` through a day and closed its months.
//
// The vendor is the one zz-vendor-choice.ts chooses, whose bills no browser
// file changes, and this file changes none: it sends the two commands of a
// vendor's access and nothing of the ledger. What the vendor must read is
// worked out here from the files the world was loaded and replayed from,
// which the `e2e` service sees at /repo, and from nothing the product
// answers. It gives that vendor a login and turns it off again, so it
// passes once for each database `make check` builds, and the files named
// `zz-…` meet a vendor whose login is disabled.
//
// The link and the password are never shown. The link is compared and
// never printed, and the password is made up here. Beyond that, nothing
// is held while a page shows the link or holds a password in a field:
// what a failed test reports holds what its first open page shows, each
// field with its value (see `whileSecretShows`).
const WORLD_DIR = "/repo/var/world/seed-1-full";
const MANAGER_EMAIL = "manager1@example.com";
const LINK_START = "/vendor-portal/activate#token=";
// The most invoices a page of the reading holds, as the vendor's page asks.
const PAGE_SIZE = 50;
// How long a step may take while a link or a password stands in a page:
// well under the test's own wait, so that the step ends first and is
// answered here (see `whileSecretShows`).
const UNSEEN_MS = 10_000;

// The words of the two screens that the test finds things by.
const SENDS_NOTHING =
  "The product sends nothing. Copy the link and send it to the vendor yourself.";
const WRONG_SIGN_IN = "Email or password is wrong";
const OWNERS_NO_ADDRESS =
  "Use the sign-in address your management company gave you.";
const COLUMNS = [
  "Invoice",
  "For",
  "Invoice day",
  "Amount",
  "Status",
  "Approved",
  "Paid",
];

type World = {
  company: { name: string };
  associations: { key: string; name: string }[];
  vendors: { key: string; name: string; email: string }[];
};

type VendorEvent = {
  type: string;
  date: string;
  association: string;
  vendor: string;
  invoice_number: string;
  description?: string;
  amount_cents?: number;
  method?: string;
  check_number?: number | null;
  reference?: string | null;
};

type State = "received" | "approved" | "paid";

/** One bill of the vendor with what became of it by the day the books of
 * its association hold. */
type Bill = {
  /** The association's name, as a page shows it. */
  association: string;
  invoiceNumber: string;
  invoiceDate: string;
  amountCents: number;
  /** What the staff wrote of the invoice, which the vendor is not shown. */
  description: string;
  state: State;
  /** The day it was approved, or null. */
  approvedOn: string | null;
  /** The day it was paid, the way, and the check's number or the
   * transfer's reference; null for a bill that is not paid. */
  payment: {
    paidDate: string;
    method: "check" | "ach";
    checkNumber: number | null;
    reference: string | null;
  } | null;
};

type Figure = { count: number; cents: number };
type Figures = {
  received: Figure;
  approved: Figure;
  paid: Figure;
  /** The days from invoice to payment, a half going up; null where no
   * bill is paid. */
  daysToPay: number | null;
};

/** What the vendor's page must show. */
type Held = {
  origin: string;
  company: string;
  vendorName: string;
  bills: Bill[];
  figures: Figures;
};

/** What the list shows: the address's `show`, its link's words and the
 * states it holds. */
type Choice = { show: string | null; words: string; states: State[] };
const NOT_PAID: Choice = {
  show: null,
  words: "Not paid",
  states: ["received", "approved"],
};
const PAID: Choice = { show: "paid", words: "Paid", states: ["paid"] };
const ALL: Choice = {
  show: "all",
  words: "All",
  states: ["received", "approved", "paid"],
};

const STATE_WORDS: Record<State, string> = {
  received: "Received",
  approved: "Approved",
  paid: "Paid",
};
// The pill a state stands in: neither of the first two asks anything of
// the vendor who reads it.
const STATE_PILL: Record<State, string> = {
  received: "pill blue",
  approved: "pill blue",
  paid: "pill green",
};

function readWorld(): World {
  return JSON.parse(readFileSync(`${WORLD_DIR}/world.json`, "utf8"));
}

/** The day the books of each association hold: the latest day its events
 * were replayed through. An association with no run has no books. */
function booksThrough(): Map<string, string> {
  const report: { association: string; through: string }[] = JSON.parse(
    readFileSync(`${WORLD_DIR}/replay-report.json`, "utf8"),
  );
  const through = new Map<string, string>();
  for (const run of report) {
    const held = through.get(run.association);
    if (held === undefined || run.through > held) {
      through.set(run.association, run.through);
    }
  }
  return through;
}

/**
 * The vendor's bills in every association that has books, each with what
 * the world's events did to it on or before the day those books hold: an
 * invoice is a bill from its day, an approval names its day, and a payment
 * its day, its way and its check's number or its transfer's reference.
 * They stand in the order of the vendor's page: by the invoice's day and
 * then by its number, each the later first. Dates are written YYYY-MM-DD
 * and the numbers in ASCII, so both compare as text.
 */
function billsOf(
  world: World,
  vendorKey: string,
  through: Map<string, string>,
): Bill[] {
  const events = readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8")
    .split("\n")
    // An event of the vendor has its key in the line.
    .filter((line) => line.includes(`"${vendorKey}"`))
    .map((line): VendorEvent => JSON.parse(line))
    .filter(
      (event) =>
        event.vendor === vendorKey &&
        event.date <= (through.get(event.association) ?? ""),
    );
  const name = (event: VendorEvent) =>
    `${event.association} ${event.invoice_number}`;
  const bills = new Map<string, Bill>();
  for (const event of events) {
    if (event.type !== "vendor_invoice_received") {
      continue;
    }
    expect(bills.has(name(event)), `${name(event)} is recorded once`).toBe(
      false,
    );
    const association = world.associations.find(
      (entry) => entry.key === event.association,
    );
    expect(association, `${event.association} is in world.json`).toBeDefined();
    expect(
      Number.isSafeInteger(event.amount_cents),
      `the amount of ${name(event)}`,
    ).toBe(true);
    bills.set(name(event), {
      association: association?.name ?? "",
      invoiceNumber: event.invoice_number,
      invoiceDate: event.date,
      amountCents: event.amount_cents ?? 0,
      description: event.description ?? "",
      state: "received",
      approvedOn: null,
      payment: null,
    });
  }
  for (const event of events) {
    if (event.type !== "vendor_bill_approved") {
      continue;
    }
    const bill = bills.get(name(event));
    expect(bill, `the approval of ${name(event)} has its bill`).toBeDefined();
    if (bill !== undefined) {
      bill.approvedOn = event.date;
      bill.state = "approved";
    }
  }
  for (const event of events) {
    if (event.type !== "vendor_payment_issued") {
      continue;
    }
    const bill = bills.get(name(event));
    expect(bill, `the payment of ${name(event)} has its bill`).toBeDefined();
    expect(
      event.method === "check" || event.method === "ach",
      `the way ${name(event)} was paid`,
    ).toBe(true);
    if (bill !== undefined) {
      // A payment of the world pays its bill whole.
      expect(event.amount_cents, `the payment of ${name(event)}`).toBe(
        bill.amountCents,
      );
      bill.payment = {
        paidDate: event.date,
        method: event.method === "check" ? "check" : "ach",
        checkNumber: event.check_number ?? null,
        reference: event.reference ?? null,
      };
      bill.state = "paid";
    }
  }
  const later = (one: string, other: string) =>
    one > other ? -1 : one < other ? 1 : 0;
  return [...bills.values()].sort(
    (one, other) =>
      later(one.invoiceDate, other.invoiceDate) ||
      later(one.invoiceNumber, other.invoiceNumber),
  );
}

/** The whole days from one day to a later one, both written YYYY-MM-DD. */
function daysBetween(from: string, to: string): number {
  const day = (text: string) => {
    const [year, month, date] = text.split("-").map(Number);
    return Date.UTC(year ?? 0, (month ?? 1) - 1, date ?? 1);
  };
  return Math.round((day(to) - day(from)) / 86_400_000);
}

/** The three figures of the vendor's page, of all its bills: for each
 * state how many bills stand in it and what they come to, and the days
 * from invoice to payment, from their sum and the number of paid bills,
 * a half going up, in whole numbers. */
function figuresOf(bills: Bill[]): Figures {
  const figure = (state: State): Figure => {
    const own = bills.filter((bill) => bill.state === state);
    return {
      count: own.length,
      cents: own.reduce((sum, bill) => sum + bill.amountCents, 0),
    };
  };
  const days = bills.flatMap((bill) =>
    bill.payment === null
      ? []
      : [daysBetween(bill.invoiceDate, bill.payment.paidDate)],
  );
  const twice = 2 * days.reduce((sum, count) => sum + count, 0) + days.length;
  return {
    received: figure("received"),
    approved: figure("approved"),
    paid: figure("paid"),
    daysToPay:
      days.length === 0
        ? null
        : (twice - (twice % (2 * days.length))) / (2 * days.length),
  };
}

/** Integer cents as "1,234.56", and "0.00" for nothing, by string
 * arithmetic of the test's own. */
function dollars(cents: number): string {
  const digits = String(Math.abs(cents)).padStart(3, "0");
  const whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${cents < 0 ? "-" : ""}${whole}.${digits.slice(-2)}`;
}

const MONTHS = [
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

/** A day in words, as the page writes one: "2025-02-03" is "Feb 3, 2025". */
function dayText(day: string): string {
  const [year = "", month = "", date = ""] = day.split("-");
  return `${MONTHS[Number(month) - 1] ?? ""} ${Number(date)}, ${year}`;
}

/** A count of invoices with its noun. */
function invoicesText(count: number): string {
  return count === 1 ? "1 invoice" : `${count} invoices`;
}

/** How a bill was paid, as its cell says under the day: a check with its
 * number, or a bank transfer with its reference. */
function howPaid(payment: NonNullable<Bill["payment"]>): string {
  return payment.method === "check"
    ? `Check ${payment.checkNumber}`
    : `Bank transfer ${payment.reference}`;
}

/** The seven cells of a bill's row. A cell with nothing to show is empty,
 * and the last holds the day of the payment and, under it, how. */
function cellsOf(bill: Bill): string[] {
  return [
    bill.invoiceNumber,
    bill.association,
    dayText(bill.invoiceDate),
    dollars(bill.amountCents),
    STATE_WORDS[bill.state],
    bill.approvedOn === null ? "" : dayText(bill.approvedOn),
    bill.payment === null
      ? ""
      : `${dayText(bill.payment.paidDate)}${howPaid(bill.payment)}`,
  ];
}

/** Every request a page makes that is not a GET, as "METHOD /path". A
 * path holds no token: a link's is in the address's fragment and in a
 * request's body, and neither is kept here. */
function watchRequests(page: Page): string[] {
  const made: string[] = [];
  page.on("request", (request) => {
    if (request.method() !== "GET") {
      made.push(`${request.method()} ${new URL(request.url()).pathname}`);
    }
  });
  return made;
}

/**
 * A step that is taken while a secret stands in a page: a password in a
 * field. When a test fails, Playwright writes what the first page still
 * open shows into the failure's report, each field with its value, and the
 * error of a step names what it typed. So such a step is given a wait of
 * its own, shorter than the test's, and where it fails the page's browser
 * is closed before anything is reported: the failure then says only what
 * did not happen.
 */
async function whileSecretShows(
  page: Page,
  step: Promise<unknown>,
  what: string,
) {
  const done = await step.then(
    () => true,
    () => false,
  );
  if (!done) {
    await page.context().close();
  }
  expect(done, what).toBe(true);
}

/** Type a password into a field and press the button that sends it, then
 * wait for the address the page leaves for, each as a step taken while
 * the password stands in the page. */
async function sendPassword(
  page: Page,
  fields: Locator[],
  secret: string,
  button: string,
  leavesFor: string | RegExp,
) {
  for (const field of fields) {
    await whileSecretShows(
      page,
      field.fill(secret, { timeout: UNSEEN_MS }),
      "the password is typed",
    );
  }
  await whileSecretShows(
    page,
    page
      .getByRole("button", { name: button, exact: true })
      .click({ timeout: UNSEEN_MS }),
    `${button} is pressed`,
  );
  await whileSecretShows(
    page,
    page.waitForURL(leavesFor, { timeout: UNSEEN_MS }),
    `${button} leads on from the page that holds the password`,
  );
}

/** What the card shows once a link was made: the link, and what stands
 * around it. */
type Shown = {
  link: string;
  state: string;
  actions: string[];
  beside: string[];
  sentence: string;
  alerts: number;
};

/**
 * Read what the card shows once a link was made, without holding any of it
 * here: the card is read while it shows the link, and nothing may fail
 * then (see `whileSecretShows`). Null where the card does not come to show
 * a link and to read "Invited" within the wait.
 */
async function readShownLink(card: Locator): Promise<Shown | null> {
  const box = card.locator("div.sign-up-link");
  const field = box.getByLabel("Sign-up link");
  const state = card.locator("p.access-state");
  try {
    await field.waitFor({ timeout: UNSEEN_MS });
    // The card is read again once the link is made: its state follows.
    await state
      .filter({ hasText: /^Invited, / })
      .waitFor({ timeout: UNSEEN_MS });
    return {
      link: await field.inputValue({ timeout: UNSEEN_MS }),
      state: (await state.textContent({ timeout: UNSEEN_MS })) ?? "",
      actions: await card
        .locator(".row-actions")
        .getByRole("button")
        .allTextContents(),
      beside: await box.getByRole("button").allTextContents(),
      sentence:
        (await box.locator("p").textContent({ timeout: UNSEEN_MS })) ?? "",
      alerts: await card.getByRole("alert").count(),
    };
  } catch {
    return null;
  }
}

/** Sign in as the manager, in a browser of its own, and open the vendor's
 * page from the list of the vendors: the page, its card "Portal access"
 * and every request the page sends that is not a GET. */
async function openVendorAsManager(
  browser: Browser,
  name: string,
): Promise<{ page: Page; card: Locator; made: string[] }> {
  const context = await browser.newContext();
  const page = await context.newPage();
  const made = watchRequests(page);
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await sendPassword(
    page,
    [page.getByLabel("Password")],
    process.env.HA_STAFF_PASSWORD ?? "",
    "Sign in",
    /\/associations$/,
  );
  // To the vendors by the side navigation, and to the vendor by its name.
  await page
    .getByRole("navigation", { name: "Main", exact: true })
    .getByRole("link", { name: "Vendors", exact: true })
    .click();
  await expect(page).toHaveURL(/\/vendors$/);
  await page.getByLabel("Search vendors").fill(name);
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page).toHaveURL(/\/vendors\?q=/);
  const row = page.locator("table.vendors tbody tr").filter({
    has: page.getByRole("link", { name, exact: true }),
  });
  await expect(row).toHaveCount(1);
  await row.getByRole("link").click();
  await expect(page).toHaveURL(/\/vendors\/[0-9a-f-]{36}$/);
  const main = page.getByRole("main");
  await expect(
    main.getByRole("heading", { name, exact: true, level: 1 }),
  ).toBeVisible();
  const card = main.locator("div.vendor-access");
  await expect(card).toHaveCount(1);
  await expect(
    card.getByRole("heading", { name: "Portal access", exact: true, level: 2 }),
  ).toBeVisible();
  return { page, card, made };
}

/** The sign-in address of the manager's company for its vendors, as the
 * card shows it under its heading: this site, and
 * /vendor-portal/signin/<company id>. */
async function signInAddressOn(card: Locator, origin: string): Promise<string> {
  const line = card
    .locator("p.access-line")
    .filter({ hasText: "Vendors sign in at" });
  await expect(line).toHaveText(/^Vendors sign in at \S+$/);
  const address = (await line.locator("span").textContent()) ?? "";
  expect(address).toMatch(/\/vendor-portal\/signin\/[0-9a-f-]{36}$/);
  expect(address.startsWith(`${origin}/vendor-portal/signin/`)).toBe(true);
  return address;
}

/**
 * The vendor's page under a choice: its address, the header, the heading
 * and its two lines, the three figures and the days to pay, the choice
 * with its link marked, the table with the bills of that choice row by
 * row, no further page, and the last line. Nothing the staff wrote of an
 * invoice is on it.
 */
async function expectInvoices(page: Page, held: Held, choice: Choice) {
  const { company, figures } = held;
  await expect(page).toHaveURL(
    `${held.origin}/vendor-portal${choice.show === null ? "" : `?show=${choice.show}`}`,
  );
  const header = page.locator("header.app-header");
  await expect(header.locator(".brand")).toHaveText(company);
  await expect(header.locator(".who")).toHaveText(held.vendorName);
  await expect(
    header.getByRole("button", { name: "Sign out", exact: true }),
  ).toBeVisible();

  const main = page.getByRole("main");
  await expect(main.getByRole("heading")).toHaveText(["Your invoices"]);
  await expect(main.locator(".invoice-company")).toHaveText(`With ${company}.`);
  await expect(main.locator(".invoice-currency")).toHaveText(
    "Amounts in US dollars.",
  );

  // The three figures, of all the vendor's bills whatever the choice: the
  // count with its noun, what the bills come to, and under the first two
  // what they wait for.
  const cards = main.locator(".invoice-figures dl > div");
  await expect(cards.locator("dt")).toHaveText([
    STATE_WORDS.received,
    STATE_WORDS.approved,
    STATE_WORDS.paid,
  ]);
  await expect(cards.nth(0).locator("dd")).toHaveText([
    invoicesText(figures.received.count),
    dollars(figures.received.cents),
    "waiting for approval",
  ]);
  await expect(cards.nth(1).locator("dd")).toHaveText([
    invoicesText(figures.approved.count),
    dollars(figures.approved.cents),
    "not yet paid",
  ]);
  await expect(cards.nth(2).locator("dd")).toHaveText([
    invoicesText(figures.paid.count),
    dollars(figures.paid.cents),
  ]);
  const days = figures.daysToPay;
  await expect(main.locator(".invoice-days")).toHaveText(
    days === null
      ? []
      : [
          `Paid ${days === 1 ? "1 day" : `${days} days`} after the invoice's day, on average.`,
        ],
  );

  // The choice: three links, in the `nav` named "Show", this one marked.
  const show = main.getByRole("navigation", { name: "Show", exact: true });
  await expect(show.getByRole("link")).toHaveText([
    NOT_PAID.words,
    PAID.words,
    ALL.words,
  ]);
  await expect(show.locator('[aria-current="page"]')).toHaveText([
    choice.words,
  ]);

  // The table, in its card: the bills of the choice, the later first.
  const table = main.locator("div.table-card").getByRole("table");
  await expect(table).toHaveCount(1);
  await expect(table.getByRole("columnheader")).toHaveText(COLUMNS);
  const expected = held.bills.filter((bill) =>
    choice.states.includes(bill.state),
  );
  expect(expected.length, `the bills under ${choice.words}`).toBeGreaterThan(0);
  const rows = table.locator("tbody tr");
  await expect(rows).toHaveCount(expected.length);
  await expect(rows.locator("td:first-child")).toHaveText(
    expected.map((bill) => bill.invoiceNumber),
  );
  for (const [place, bill] of expected.entries()) {
    const where = `${bill.invoiceNumber} under ${choice.words}`;
    const row = rows.nth(place);
    await expect(row.locator("td"), where).toHaveText(cellsOf(bill));
    await expect(row.locator(".pill"), where).toHaveText([
      STATE_WORDS[bill.state],
    ]);
    await expect(row.locator(".pill"), where).toHaveClass(
      STATE_PILL[bill.state],
    );
    // The payment's cell: the day, and under it how.
    await expect(row.locator(".invoice-paid-day"), where).toHaveText(
      bill.payment === null ? [] : [dayText(bill.payment.paidDate)],
    );
    await expect(row.locator(".invoice-how"), where).toHaveText(
      bill.payment === null ? [] : [howPaid(bill.payment)],
    );
  }
  // One page: no cursor stands, so nothing more is offered.
  await expect(
    main.getByRole("button", { name: "Load more", exact: true }),
  ).toHaveCount(0);
  await expect(main.locator(".invoice-record")).toHaveText(
    `This is what ${company} holds on record. To ask about an invoice, write to them.`,
  );
  // What the staff wrote of an invoice is not shown to its vendor.
  for (const bill of held.bills) {
    expect(bill.description, bill.invoiceNumber).not.toBe("");
    await expect(page.getByText(bill.description)).toHaveCount(0);
  }
}

/** Follow a choice by its link in the `nav` named "Show": "Paid" is a
 * figure's name, a column and a pill as well. */
async function follow(page: Page, choice: Choice) {
  await page
    .getByRole("main")
    .getByRole("navigation", { name: "Show", exact: true })
    .getByRole("link", { name: choice.words, exact: true })
    .click();
}

// protects=criterion 16 of docs/specs/m3-5-a-vendors-own-view.md, in a real browser: a manager invites a vendor from the card "Portal access" of the vendor's page and takes the sign-up link the card shows; the vendor opens it in a browser of its own, sets a password, and reads its three figures, the days to pay and every one of its invoices as the world's own events have them, under "Not paid", "Paid" and "All"; signs out, at which a second tab of its browser that shows its page arrives at the company's sign-in page by itself (C2-16 of docs/specs/c2-a-second-round-of-repairs.md), and signs in again at the address the card shows for the company; is refused the staff's app and the owner's; and once the manager disables the login, the vendor's next request leaves it at the sign-in, where the password no longer signs in;
// fails_when=the card does not open on "No login" with the one button Invite, does not show the sign-in address of the company, or after the press does not show a link of this site, "Invited" with its day and the buttons New link and Disable; the link does not open the page that sets a password for the vendor's address, or leaves its token in the address; the vendor's page shows another company or vendor, a figure, a count, a noun or the days to pay that differ from the ones worked out from events.jsonl, a row too many or too few, a row out of order, a cell that differs in the invoice's number, its association, a day, the amount, the state or its pill, the day it was approved, the day it was paid, the way or the transfer's reference, a button Load more, or a description of an invoice; a choice is not a link of the `nav` Show, does not keep its address or is not marked; signing out does not lead to the company's sign-in address, or signing in there does not show the same page; the second tab still shows the vendor's page, or stands at another address than the company's sign-in page, after the first tab signed out; the vendor's session is answered anything but 401 by `GET /api/me` or `GET /api/portal/me`, or opening `/` or `/portal` shows anything but those apps' own sign-in, or ends the vendor's session; the card does not then read "Active" with "Signs in as" and the vendor's address, or after Disable "Disabled" with the one button Enable; the vendor's next request does not lead to the sign-in, or the password still signs in; the world's files give the vendor anything but two bills in one association, one approved and one paid by a bank transfer with its reference; or a page sends a request that is not a GET beyond the sign-ins, the invite, the taking of its link, the change of access, and the vendor's own five;
// no_claim=Chromium only; one vendor, the one zz-vendor-choice.ts chooses, with bills in one association, since `make check` gives books to `assoc-001` alone before this file runs; so a received bill, a check's number, a second association and a second page are not met here: the page tests hold them with answers written out, and the photographs' file draws them from made-up values. The figures are worked out here from world.json, events.jsonl and replay-report.json, by the rule of a bill's state written out a second time. The password is made up here and never shown, and the link is compared and never shown; what the card shows beside a link is read once and held after the manager's browser is closed, so the card is not watched while it shows one. That a link works once, the lockout, and what the server refuses of another vendor's bills are the server's own tests. The second tab is a second page of the vendor's browser context, opened at the portal's own address and closed before the step ends: a sign-in in another tab, and a browser with no BroadcastChannel, are the page tests'.
test("a manager invites a vendor, who sets a password and reads where its invoices stand", async ({
  browser,
}) => {
  expect(process.env.HA_STAFF_PASSWORD, "HA_STAFF_PASSWORD").toBeTruthy();
  const world = readWorld();
  const chosen = chooseVendor();
  const vendor = world.vendors.find((entry) => entry.key === chosen.key);
  expect(vendor, `${chosen.key} is in world.json`).toBeDefined();
  const email = vendor?.email ?? "";
  expect(email).toMatch(/^[a-z0-9.-]+@example\.com$/);
  expect(chosen.name).toBeTruthy();
  expect(vendor?.name).toBe(chosen.name);
  const company = world.company.name;
  expect(company).toBeTruthy();
  // The vendor is neither of the two whose bills an earlier browser file
  // changes: its figures are those of the events alone.
  expect(chosen.key).not.toBe(chosen.vendorOfFirstOpenInvoice);
  expect(chosen.key).not.toBe(chosen.firstVendorByKey);

  // What the vendor must read, from the world's files. At the day the
  // books hold it has two bills in one association, on one page: one
  // approved and not paid, and one paid by a bank transfer with its
  // reference.
  const bills = billsOf(world, chosen.key, booksThrough());
  const figures = figuresOf(bills);
  expect(bills).toHaveLength(2);
  expect(bills.length).toBeLessThanOrEqual(PAGE_SIZE);
  expect(new Set(bills.map((bill) => bill.association)).size).toBe(1);
  expect(bills.map((bill) => bill.state).sort()).toEqual(["approved", "paid"]);
  const approved = bills.find((bill) => bill.state === "approved");
  const paid = bills.find((bill) => bill.state === "paid");
  expect(approved?.approvedOn).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  expect(approved?.payment).toBeNull();
  expect(paid?.approvedOn).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  expect(paid?.payment?.method).toBe("ach");
  expect(paid?.payment?.checkNumber).toBeNull();
  expect(paid?.payment?.reference).toMatch(/^\S+$/);
  expect(figures.received).toEqual({ count: 0, cents: 0 });
  expect(figures.approved.count).toBe(1);
  expect(figures.paid.count).toBe(1);
  // The figures the helper works out for the staff's page of the same
  // vendor are the same ones.
  expect(bills.length).toBe(chosen.billCount);
  expect(figures.paid).toEqual({
    count: chosen.paidCount,
    cents: chosen.paidCents,
  });
  expect(figures.approved.count).toBe(chosen.approvedCount);
  expect(figures.received.count).toBe(chosen.openCount);
  expect(figures.received.cents + figures.approved.cents).toBe(
    chosen.waitingCents,
  );
  expect(figures.daysToPay).toBe(chosen.daysToPay);

  // The manager: the vendor's page, and its card "Portal access". The
  // vendor has no login, and is offered an invite and nothing else.
  const first = await openVendorAsManager(browser, chosen.name);
  const origin = new URL(first.page.url()).origin;
  await expect(first.page.locator("p.vendor-line")).toContainText(email);
  await expect(first.card.locator("p.access-state")).toHaveText("No login");
  await expect(first.card.locator("p.access-state .pill")).toHaveClass(
    "pill grey",
  );
  await expect(first.card.getByRole("button")).toHaveText(["Invite"]);
  await expect(first.card.locator("p.access-line").first()).toHaveText(
    SENDS_NOTHING,
  );
  const signInAddress = await signInAddressOn(first.card, origin);
  await expect(first.card.locator("div.sign-up-link")).toHaveCount(0);

  // One press invites the vendor and takes the invite's link, which the
  // card shows.
  await first.card.getByRole("button", { name: "Invite", exact: true }).click();
  // What the card then shows is read, and the manager's browser is closed
  // before any of it is held: nothing fails while a page shows the link.
  const shown = await readShownLink(first.card);
  await first.page.context().close();
  expect(
    shown !== null,
    "the card shows a sign-up link and reads Invited",
  ).toBe(true);
  const link = shown?.link ?? "";
  // Compared without being shown: a link must never be in a test's output.
  expect(
    link.startsWith(`${origin}${LINK_START}`) &&
      link.length > origin.length + LINK_START.length + 40,
    "the field holds a sign-up link of this site",
  ).toBe(true);
  expect(shown?.alerts, "the card says nothing went wrong").toBe(0);
  expect(shown?.state).toMatch(
    /^Invited, link expires [A-Z][a-z]{2} \d{1,2}, \d{4}$/,
  );
  expect(shown?.actions).toEqual(["New link", "Disable"]);
  expect(shown?.beside).toEqual(["Copy"]);
  expect(shown?.sentence).toMatch(
    /^Give this link to the vendor\. It works once and expires on [A-Z][a-z]{2} \d{1,2}, \d{4}\.$/,
  );
  // The manager's page sent the sign-in, the invite and the taking of its
  // link, and nothing else: no command of the ledger.
  expect(first.made).toEqual([
    "POST /api/auth/login",
    "POST /api/commands/invite_vendor",
    expect.stringMatching(/^POST \/api\/vendor-invites\/[0-9a-f-]{36}\/link$/),
  ]);

  // The vendor, in a browser with no cookies. The password is made up
  // here and never shown.
  const password = `e2e-${randomUUID()}`;
  const context = await browser.newContext();
  const page = await context.newPage();
  const made = watchRequests(page);
  // Opened so that a failure says only that it failed: the error of a
  // navigation names its address, and the address is the link. The wait is
  // its own, so that the navigation ends before the test's does.
  const opened = await page.goto(link, { timeout: UNSEEN_MS }).then(
    () => true,
    () => false,
  );
  expect(opened, "the sign-up link opens").toBe(true);
  await expect(
    page.getByRole("heading", {
      name: `Set a password for ${email}`,
      exact: true,
    }),
  ).toBeVisible();
  // The token is no longer in the address. Compared without being shown:
  // if it were still there, the address would be the link.
  await expect
    .poll(() => page.url() === `${origin}/vendor-portal/activate`, {
      message: "the address is /vendor-portal/activate, with no token after it",
    })
    .toBe(true);
  await sendPassword(
    page,
    [
      page.getByLabel("Password", { exact: true }),
      page.getByLabel("Repeat password"),
    ],
    password,
    "Set password",
    `${origin}/vendor-portal`,
  );

  // The vendor's one page, which opens on what is not paid; then what is
  // paid, and all, each by its link and at its own address; and back.
  const held: Held = {
    origin,
    company,
    vendorName: chosen.name,
    bills,
    figures,
  };
  await expectInvoices(page, held, NOT_PAID);
  await follow(page, PAID);
  await expectInvoices(page, held, PAID);
  await follow(page, ALL);
  await expectInvoices(page, held, ALL);
  await follow(page, NOT_PAID);
  await expectInvoices(page, held, NOT_PAID);

  // A second tab of the same browser, which shares the vendor's session
  // and shows the vendor's page (C2-16). It is opened at the portal's own
  // address: it is shown no link and handed no password.
  const otherTab = await context.newPage();
  await otherTab.goto("/vendor-portal");
  await expect(
    otherTab.getByRole("heading", { name: "Your invoices", exact: true }),
  ).toBeVisible();
  await expect(otherTab.getByRole("banner")).toContainText(chosen.name);

  // Signed out, the page shown is the sign-in page of that company for
  // its vendors, the address the card shows, and /vendor-portal leads to
  // it too.
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(page).toHaveURL(signInAddress);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  // The second tab was told, and arrives at that sign-in page by itself:
  // nothing was pressed in it.
  await expect(otherTab).toHaveURL(signInAddress);
  await expect(
    otherTab.getByRole("heading", { name: "Sign in" }),
  ).toBeVisible();
  await expect(otherTab.getByRole("banner")).toHaveCount(0);
  await otherTab.close();
  await page.goto("/vendor-portal");
  await expect(page).toHaveURL(signInAddress);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();

  // Signed in again with the email and the password: the same page.
  await page.getByLabel("Email").fill(email);
  await sendPassword(
    page,
    [page.getByLabel("Password")],
    password,
    "Sign in",
    `${origin}/vendor-portal`,
  );
  await expectInvoices(page, held, NOT_PAID);

  // A vendor's session opens nothing of the staff's app and nothing of
  // the owner's: each asks who is signed in at its own endpoint, is
  // answered 401, and shows its own sign-in. The vendor's own endpoint
  // answers the same session.
  for (const [address, status] of [
    ["/api/vendor-portal/me", 200],
    ["/api/me", 401],
    ["/api/portal/me", 401],
  ] as const) {
    const answer = await page.request.get(address);
    expect(answer.status(), `GET ${address}`).toBe(status);
  }
  await page.goto("/");
  await expect(page).toHaveURL(`${origin}/signin`);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await expect(page.getByText(chosen.name)).toHaveCount(0);
  await page.goto("/portal");
  await expect(page).toHaveURL(`${origin}/portal/signin`);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await expect(
    page.getByText(OWNERS_NO_ADDRESS, { exact: true }),
  ).toBeVisible();
  await expect(page.getByText(chosen.name)).toHaveCount(0);
  // Neither refusal ended the vendor's session.
  await page.goto("/vendor-portal");
  await expectInvoices(page, held, NOT_PAID);

  // The manager, signed in again: the card reads "Active", with the
  // address the vendor signs in with. Disable turns the access off.
  const second = await openVendorAsManager(browser, chosen.name);
  await expect(second.card.locator("p.access-state")).toHaveText("Active");
  await expect(second.card.locator("p.access-state .pill")).toHaveClass(
    "pill green",
  );
  await expect(second.card.getByRole("button")).toHaveText([
    "Reset link",
    "Disable",
  ]);
  await expect(second.card.locator("p.access-line")).toHaveText([
    SENDS_NOTHING,
    `Vendors sign in at ${signInAddress}`,
    `Signs in as ${email}.`,
  ]);
  await second.card
    .getByRole("button", { name: "Disable", exact: true })
    .click();
  await expect(second.card.locator("p.access-state")).toHaveText("Disabled");
  await expect(second.card.locator("p.access-state .pill")).toHaveClass(
    "pill grey",
  );
  await expect(second.card.getByRole("button")).toHaveText(["Enable"]);
  await expect(second.card.locator("p.access-line")).toHaveText([
    SENDS_NOTHING,
    `Vendors sign in at ${signInAddress}`,
  ]);
  await expect(second.card.getByRole("alert")).toHaveCount(0);
  expect(second.made).toEqual([
    "POST /api/auth/login",
    "POST /api/commands/set_vendor_portal_access",
  ]);
  await second.page.context().close();

  // The vendor's next request, the reading of another choice, is answered
  // 401, and the page leaves for the company's sign-in.
  await follow(page, ALL);
  await expect(page).toHaveURL(signInAddress);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  const me = await page.request.get("/api/vendor-portal/me");
  expect(me.status(), "GET /api/vendor-portal/me").toBe(401);
  // And the password signs in no longer. A refused sign-in leaves the
  // password in its field, so what the page then says is read, and the
  // vendor's browser is closed before any of it is held.
  await page.getByLabel("Email").fill(email);
  await whileSecretShows(
    page,
    page.getByLabel("Password").fill(password, { timeout: UNSEEN_MS }),
    "the password is typed",
  );
  await whileSecretShows(
    page,
    page
      .getByRole("button", { name: "Sign in", exact: true })
      .click({ timeout: UNSEEN_MS }),
    "Sign in is pressed",
  );
  const refusal = await page
    .getByRole("alert")
    .textContent({ timeout: UNSEEN_MS })
    .then(
      (text) => text,
      () => null,
    );
  const stayed = page.url() === signInAddress;
  await context.close();
  expect(refusal, "what the sign-in page says of the password").toBe(
    WRONG_SIGN_IN,
  );
  expect(stayed, "the page is still the company's sign-in").toBe(true);

  // What the vendor's browser sent that is not a GET: the link's two
  // requests, the sign-out and the two sign-ins. No command.
  expect(made).toEqual([
    "POST /api/vendor-portal/invite",
    "POST /api/vendor-portal/activate",
    "POST /api/vendor-portal/logout",
    "POST /api/vendor-portal/login",
    "POST /api/vendor-portal/login",
  ]);
});

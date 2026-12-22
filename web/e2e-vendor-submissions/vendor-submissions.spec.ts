import { randomUUID } from "node:crypto";
import { mkdirSync, readFileSync, rmSync, statSync } from "node:fs";
import {
  type Browser,
  expect,
  type Locator,
  type Page,
  test,
} from "@playwright/test";
import { chooseVendor } from "../e2e/zz-vendor-choice";

// Two invoices a vendor sends from its portal, one of which a person
// records and the other of which a person returns
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md, "The demo and the gate"),
// against the real server.
//
// It runs alone, by `playwright.vendor-submissions.config.ts`, after every
// other browser file but the inbox's, which opens no invoice from a vendor.
// It invites the last vendor by key with an invoice in `assoc-001` by the
// day the replay of its books went through, whom no other browser file
// signs in and whose bills none changes. An invoice that was sent is never
// changed or deleted, a bill is not taken back, and a vendor has one login,
// so this file passes once for each database `make check` builds.
//
// It leaves one more bill of `assoc-001` to approve, one more vendor with a
// login, one submission recorded and one returned. Neither waits, so the
// count beside "Invoice inbox" is after it what it was before.
//
// The association, the vendor and the company are the world's files'; no
// name of the world is written here. The numbers, the amounts, what the
// invoices were for and the reason are made up for this file.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
const MANAGER_EMAIL = "manager1@example.com";
const WIDE = { width: 1440, height: 960 };
const NARROW = { width: 390, height: 844 };
const LINK_START = "/vendor-portal/activate#token=";
// How long a step may take while a link or a password stands in a page.
const UNSEEN_MS = 10_000;

const LOOK_DIR = "/repo/var/look";
const THE_STAFFS_FORM = "122-vendor-invoice-record-form";
const THE_VENDORS_PAGE = "123-vendor-sends-invoice";
const NAMES = [THE_STAFFS_FORM, THE_VENDORS_PAGE];
const taken: string[] = [];

// The month of this day is open in the books of `assoc-001`.
const DAY = "2025-03-10";
const DAY_IN_WORDS = "Mar 10, 2025";
type Invoice = { number: string; amount: string; description: string };
const TO_RECORD: Invoice = {
  number: "DEMO-VS-0001",
  amount: "1,284.50",
  description: "Repair of the irrigation valve at the front gate",
};
const TO_RETURN: Invoice = {
  number: "DEMO-VS-0002",
  amount: "310.00",
  description: "Second visit to the clubhouse sink",
};
const REASON =
  "The second visit was under warranty.\nPlease send it again without the call-out fee.";
// The expense account of a plumber, in every association's chart.
const TRADE = "plumbing";
const ACCOUNT = /^6200 /;
const ANOTHER = "Another association";

test.use({ viewport: WIDE, timezoneId: "America/Los_Angeles" });

type World = {
  company: { name: string };
  associations: { key: string; name: string }[];
  vendors: { key: string; name: string; email: string; trade: string }[];
};
type VendorEvent = {
  type: string;
  date: string;
  association: string;
  vendor: string;
};

/** The day the books of each association hold: the latest its events were
 * replayed through. */
function booksThrough(): Map<string, string> {
  const report: { association: string; through: string }[] = JSON.parse(
    readFileSync(`${WORLD_DIR}/replay-report.json`, "utf8"),
  );
  const through = new Map<string, string>();
  for (const run of report) {
    if (run.through > (through.get(run.association) ?? "")) {
      through.set(run.association, run.through);
    }
  }
  return through;
}

/** Who sends, for which association, and the names of the associations it
 * has a bill of, all from the world's files. */
function cast() {
  const world: World = JSON.parse(
    readFileSync(`${WORLD_DIR}/world.json`, "utf8"),
  );
  const through = booksThrough();
  const invoices = readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8")
    .split("\n")
    .filter((line) => line.includes('"vendor_invoice_received"'))
    .map((line): VendorEvent => JSON.parse(line))
    .filter(
      (event) =>
        event.type === "vendor_invoice_received" &&
        event.date <= (through.get(event.association) ?? ""),
    );
  const key = invoices
    .filter((event) => event.association === ASSOCIATION_KEY)
    .map((event) => event.vendor)
    .sort()
    .at(-1);
  const vendor = world.vendors.find((one) => one.key === key);
  const nameOf = (association: string) =>
    world.associations.find((one) => one.key === association)?.name ?? "";
  if (vendor === undefined) {
    throw new Error(`no vendor has an invoice in ${ASSOCIATION_KEY}`);
  }
  // The vendor is none of the three whose bills or login another browser
  // file changes or reads.
  const chosen = chooseVendor();
  if (
    [
      chosen.key,
      chosen.vendorOfFirstOpenInvoice,
      chosen.firstVendorByKey,
    ].includes(vendor.key)
  ) {
    throw new Error(
      `${vendor.key} is a vendor another browser file opens or changes: this file needs one of its own`,
    );
  }
  if (vendor.trade !== TRADE) {
    throw new Error(`${vendor.key} is no plumber, and the form opens on 6200`);
  }
  const known = new Set(
    invoices
      .filter((event) => event.vendor === vendor.key)
      .map((event) => nameOf(event.association)),
  );
  return {
    company: world.company.name,
    association: nameOf(ASSOCIATION_KEY),
    vendor,
    known: [...known].sort(),
  };
}

/** A page of its own, signed in as the manager. */
async function signedInStaff(browser: Browser): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(process.env.HA_STAFF_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
  return page;
}

/** Nothing moves sideways: the document is no wider than the window. */
async function expectFits(page: Page, where: string): Promise<void> {
  const [document, window] = await page.evaluate(() => [
    globalThis.document.documentElement.scrollWidth,
    globalThis.innerWidth,
  ]);
  expect(document, where).toBeLessThanOrEqual(window ?? 0);
}

/** The page as it stands fits both windows, and is left at the wide one. */
async function expectFitsBoth(page: Page, where: string): Promise<void> {
  await expectFits(page, `${where} at 1440 by 960`);
  await page.setViewportSize(NARROW);
  await expectFits(page, `${where} at 390 by 844`);
  await page.setViewportSize(WIDE);
}

async function photograph(page: Page, name: string): Promise<void> {
  mkdirSync(LOOK_DIR, { recursive: true });
  const path = `${LOOK_DIR}/${name}.png`;
  // An older run's file is taken away first, so that a photograph that
  // could not be written is not mistaken for one that was.
  rmSync(path, { force: true });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.mouse.move(0, 0);
  await page.screenshot({ path, fullPage: true });
  expect(statSync(path).size, name).toBeGreaterThan(0);
  taken.push(name);
}

/** Presses Invite on the vendor's page and reads the link the card shows,
 * or null where none is shown. It asserts nothing: a failure's report would
 * hold the link. The page leaves the link before this answers. */
async function invites(page: Page): Promise<string | null> {
  try {
    const card = page.locator("div.vendor-access");
    await card
      .getByRole("button", { name: "Invite", exact: true })
      .click({ timeout: UNSEEN_MS });
    return await card
      .getByLabel("Sign-up link")
      .inputValue({ timeout: UNSEEN_MS });
  } catch {
    return null;
  } finally {
    await page.goto("/invoices");
  }
}

/** Opens the link and sets a made-up password. It answers how far it came
 * and asserts nothing: a failure's message, and the picture Playwright
 * takes of it, would hold the link or the password. */
async function setsPassword(page: Page, link: string): Promise<string> {
  let step = "open the link";
  try {
    await page.goto(link);
    const password = `e2e-${randomUUID()}`;
    step = "type the password";
    await page
      .getByLabel("Password", { exact: true })
      .fill(password, { timeout: UNSEEN_MS });
    await page
      .getByLabel("Repeat password")
      .fill(password, { timeout: UNSEEN_MS });
    step = "set the password";
    await page
      .getByRole("button", { name: "Set password" })
      .click({ timeout: UNSEEN_MS });
    step = "arrive at the vendor's invoices";
    await page.waitForURL(/\/vendor-portal$/, { timeout: UNSEEN_MS });
    return "done";
  } catch {
    await page.close();
    return step;
  }
}

/** A field of a form, by its role and its name: a label's own text holds
 * the choices of its list as well. */
function field(form: Locator, name: string): Locator {
  return form
    .getByRole("combobox", { name, exact: true })
    .or(form.getByRole("textbox", { name, exact: true }));
}

/** The vendor fills in the form and sends it. */
async function sends(
  page: Page,
  association: string,
  invoice: Invoice,
): Promise<void> {
  const form = page.locator("form.invoice-form");
  await field(form, "Association").selectOption({ label: association });
  await field(form, "Invoice number").fill(invoice.number);
  await field(form, "Invoice date").fill(DAY);
  await field(form, "Amount").fill(invoice.amount);
  await field(form, "What it was for").fill(invoice.description);
  await form.getByRole("button", { name: "Send invoice" }).click();
}

/** A count drawn beside a link: the number, or nothing where it is zero.
 * Words for assistive technology alone follow the number. */
async function expectCount(drawn: Locator, count: number): Promise<void> {
  if (count === 0) {
    await expect(drawn).toHaveCount(0);
  } else {
    await expect(drawn).toHaveText(new RegExp(`^${count}(?![0-9])`));
  }
}

// protects=the gate of docs/specs/m3-6-a-vendor-sends-an-invoice.md, in a real browser: a vendor a manager invited sends two invoices from its portal; the manager finds both on Work and under the inbox's tab "From vendors", with the count beside "Invoice inbox" the sum of the two tabs'; records one, on a form that opens with what the vendor typed and the account of its trade, and returns the other with a reason; and the vendor reads the one among its invoices as "Received" and the other's reason where it sent it, with nothing moving sideways at either size;
// fails_when=the vendor of the world's files is one another browser file opens or changes, or is no plumber; the vendor's form offers other associations than those it has a bill of and "Another association", or is not cleared once it sent; what was sent is missing from the vendor's list; a count is not what it was with two more, or is not after it what it was before; Work shows what an invoice was for; the staff's form opens on another value than the vendor typed or another account than 6200; recording or returning sends another command than its own one; the bill is not on the association's Bills page once, "To approve"; the vendor's list still holds the recorded one or lacks the returned one's reason; a staff member's address stands on the vendor's page; or a page is wider than its window;
// no_claim=Chromium only; one vendor and one association, chosen from the list and not typed. Every refusal, a corrected number, an inactive vendor and an invoice sent again are the page's and the server's own tests.
test("a vendor sends two invoices, a manager records one and returns the other, and the vendor reads both results", async ({
  browser,
}) => {
  expect(process.env.HA_STAFF_PASSWORD, "HA_STAFF_PASSWORD").toBeTruthy();
  const { company, association, vendor, known } = cast();
  const staff = await signedInStaff(browser);
  const posted: string[] = [];
  staff.on("request", (request) => {
    const command = /\/api\/commands\/([a-z_]+)$/.exec(request.url());
    if (request.method() === "POST" && command) {
      posted.push(command[1] ?? "");
    }
  });
  const side = staff.getByRole("navigation", { name: "Main", exact: true });
  const main = staff.getByRole("main");
  const beside = side
    .getByRole("link", { name: "Invoice inbox", exact: true })
    .locator(".place-count");
  const tab = (name: string) =>
    main
      .getByRole("navigation", { name: "Invoices", exact: true })
      .getByRole("link", { name, exact: true })
      .locator(".tab-count");

  // What waits before the vendor sends anything: the emails alone.
  const answer = await staff.request.get("/api/work/waiting");
  expect(answer.status()).toBe(200);
  const before: { invoice_emails: number; vendor_submissions: number } =
    await answer.json();
  expect(before.vendor_submissions).toBe(0);
  const emails = before.invoice_emails;

  // The manager invites the vendor from the vendor's page.
  await side.getByRole("link", { name: "Vendors", exact: true }).click();
  await staff.getByLabel("Search vendors").fill(vendor.name);
  await staff.getByRole("button", { name: "Search", exact: true }).click();
  await expect(staff).toHaveURL(/\/vendors\?q=/);
  const found = staff.locator("table.vendors tbody tr").filter({
    has: staff.getByRole("link", { name: vendor.name, exact: true }),
  });
  await expect(found).toHaveCount(1);
  await found.getByRole("link").click();
  await expect(staff).toHaveURL(/\/vendors\/[0-9a-f-]{36}$/);
  await expect(staff.locator("p.vendor-line")).toContainText(vendor.email);
  await expect(
    staff.locator("div.vendor-access p.access-state"),
    "the vendor has no login: this file passes once for each database",
  ).toHaveText("No login");
  const link = await invites(staff);
  // Said without the link: a link must never be in a test's output.
  const usable = link?.includes(LINK_START) === true;
  expect(usable, "the card shows a sign-up link").toBe(true);

  const sender = await (await browser.newContext()).newPage();
  const came = await setsPassword(sender, link ?? "");
  expect(came, "the vendor opens the link and sets a password").toBe("done");

  // The vendor goes from its invoices to the form. It offers the
  // associations the vendor has a bill of, and "Another association".
  await sender.getByRole("link", { name: "Send an invoice" }).click();
  await expect(sender).toHaveURL(/\/vendor-portal\/send$/);
  await expect(
    sender.getByText(
      `Send an invoice to ${company}. It is not a bill until their staff record it.`,
    ),
  ).toBeVisible();
  const form = sender.locator("form.invoice-form");
  const choices = field(form, "Association").locator("option");
  await expect(choices.last()).toHaveText(ANOTHER);
  const offered = (await choices.allTextContents())
    .filter((name) => name !== ANOTHER && name !== "Choose an association")
    .sort();
  expect(offered).toEqual(known);
  expect(offered).toContain(association);

  const sent = sender.locator("ul.invoice-sent > li");
  await expect(sent).toHaveCount(0);
  for (const [place, invoice] of [TO_RECORD, TO_RETURN].entries()) {
    await sends(sender, association, invoice);
    await expect(sent).toHaveCount(place + 1);
    await expect(
      form.getByText(`Your invoice was sent to the staff of ${company}.`),
    ).toBeVisible();
    // The form is cleared, and the last one sent stands first.
    await expect(field(form, "Invoice number")).toHaveValue("");
    await expect(field(form, "Amount")).toHaveValue("");
    const latest = sent.first();
    for (const words of [
      invoice.number,
      association,
      DAY_IN_WORDS,
      invoice.amount,
    ]) {
      await expect(latest).toContainText(words);
    }
    await expect(latest.locator(".pill")).toHaveText("Sent");
    await expect(latest.locator(".pill")).toHaveClass("pill blue");
  }
  await expectFitsBoth(sender, "the vendor's page with two invoices sent");

  // The manager finds both on Work, which names each by its vendor and
  // holds nothing else the vendor wrote, and follows the older one.
  await staff.goto("/work");
  const waits = main.locator('a[href^="/invoices/from-vendors/"]');
  await expect(waits).toHaveCount(2);
  for (const place of [0, 1]) {
    await expect(waits.nth(place)).toContainText(vendor.name);
  }
  await expect(main).not.toContainText(TO_RECORD.description);
  await expect(main).not.toContainText(TO_RETURN.description);
  await expectCount(beside, emails + 2);
  await waits.first().click();
  await expect(staff).toHaveURL(/\/invoices\/from-vendors\/[0-9a-f-]{36}$/);
  await expectCount(tab("Email"), emails);
  await expectCount(tab("From vendors"), 2);
  const rows = main.locator("table.submission-table tbody tr");
  await expect(rows).toHaveCount(2);
  const pane = main.locator(".inbox-detail");
  const opened = (invoice: Invoice) =>
    pane.getByRole("heading", {
      name: `Invoice ${invoice.number} from ${vendor.name}`,
      exact: true,
      level: 2,
    });
  await expect(opened(TO_RECORD)).toBeVisible();
  await expect(pane.locator("dl.email-head > dd.pill")).toHaveText("To record");
  await expectFitsBoth(staff, "the tab From vendors with one opened");

  // The form opens with what the vendor typed and its trade's account.
  await pane.getByRole("button", { name: "Record the bill" }).click();
  const record = main.locator(".inbox-record");
  await expect(
    record.getByText(
      "These fields came from the vendor. Check them before you record the bill.",
    ),
  ).toBeVisible();
  const chosen = (name: string) =>
    field(record, name).locator("option:checked");
  await expect(chosen("Association")).toHaveText(association);
  await expect(record.locator(".submission-vendor dd")).toHaveText(vendor.name);
  await expect(field(record, "Vendor")).toHaveCount(0);
  await expect(field(record, "Invoice number")).toHaveValue(TO_RECORD.number);
  await expect(field(record, "Invoice date")).toHaveValue(DAY);
  await expect(field(record, "Amount")).toHaveValue(TO_RECORD.amount);
  await expect(chosen("Fund")).toHaveText("Operating fund");
  await expect(chosen("Account")).toHaveText(ACCOUNT);
  await expect(field(record, "Description")).toHaveValue(TO_RECORD.description);
  await expectFitsBoth(staff, "the form that records the bill");
  await photograph(staff, THE_STAFFS_FORM);
  await record.getByRole("button", { name: "Record bill" }).click();

  // The bill stands in the pane, with nothing that differs from what was
  // sent, and one invoice waits.
  await expect(record).toHaveCount(0);
  await expect(pane.locator("dl.email-head > dd.pill")).toHaveText("Recorded");
  await expect(pane.locator("dl.recorded-bill dd")).toHaveText([
    TO_RECORD.number,
    association,
    DAY_IN_WORDS,
    TO_RECORD.amount,
  ]);
  await expect(pane.locator(".submission-differs")).toHaveCount(0);
  await expect(
    pane.getByRole("button", { name: "Record the bill" }),
  ).toHaveCount(0);
  await expect(rows).toHaveCount(1);
  await expectCount(beside, emails + 1);

  // The other is returned, with a reason.
  await expect(rows).toContainText(TO_RETURN.number);
  await rows.getByRole("link").click();
  await expect(opened(TO_RETURN)).toBeVisible();
  await pane.getByRole("button", { name: "Return to the vendor" }).click();
  await expect(pane.getByText("The vendor reads this.")).toBeVisible();
  await field(pane, "Reason").fill(REASON);
  await pane.getByRole("button", { name: "Return invoice" }).click();
  await expect(pane.locator("dl.email-head > dd.pill")).toHaveText("Returned");
  await expect(pane.locator(".submission-reason")).toHaveText(REASON);
  await expect(main.getByText("No invoice from a vendor waits.")).toBeVisible();
  // Nothing this file leaves waits: the counts are what they were.
  await expectCount(tab("Email"), emails);
  await expectCount(tab("From vendors"), 0);
  await expectCount(beside, emails);
  await expectFitsBoth(staff, "the tab From vendors with one returned");
  expect(posted).toEqual([
    "invite_vendor",
    "record_vendor_invoice",
    "return_vendor_submission",
  ]);

  // The bill is on the association's Bills page, once, to approve.
  await main.getByLabel("Status").selectOption({ label: "Recorded" });
  await rows
    .filter({ hasText: TO_RECORD.number })
    .getByRole("link", { name: vendor.name, exact: true })
    .click();
  await pane.getByRole("link", { name: `Bills of ${association}` }).click();
  const bills = main.locator("table.bills tbody tr");
  await expect(bills.first()).toBeVisible();
  const more = main.getByRole("button", { name: "Load more" });
  while ((await more.count()) > 0) {
    const shown = await bills.count();
    await more.click();
    await expect(bills).not.toHaveCount(shown);
  }
  const bill = bills.filter({
    has: staff.getByRole("cell", { name: TO_RECORD.number, exact: true }),
  });
  await expect(bill).toHaveCount(1);
  await expect(bill).toContainText(vendor.name);
  await expect(bill).toContainText(TO_RECORD.amount);
  await expect(bill).toContainText("To approve");
  await expect(
    bills.filter({
      has: staff.getByRole("cell", { name: TO_RETURN.number, exact: true }),
    }),
  ).toHaveCount(0);

  // The vendor reads why the one was returned where it sent it. The other
  // has left that list.
  await sender.reload();
  await expect(sent).toHaveCount(1);
  await expect(sent).toContainText(TO_RETURN.number);
  await expect(sent.locator(".pill")).toHaveText("Returned");
  await expect(sent.locator(".pill")).toHaveClass("pill amber");
  await expect(sent.locator(".invoice-reason")).toHaveText(REASON);
  await expect(sent).toContainText("Correct it and send it again.");
  await expect(sender.locator("body")).not.toContainText(MANAGER_EMAIL);
  await expectFitsBoth(sender, "the vendor's page with one returned");
  await photograph(sender, THE_VENDORS_PAGE);

  // And the one that was recorded stands among its invoices, as received.
  await sender.getByRole("link", { name: "Back to your invoices" }).click();
  await expect(sender).toHaveURL(/\/vendor-portal$/);
  const invoices = sender.locator("table.invoice-table tbody tr");
  const received = invoices.filter({
    has: sender.getByRole("cell", { name: TO_RECORD.number, exact: true }),
  });
  await expect(received).toHaveCount(1);
  await expect(received).toContainText(association);
  await expect(received).toContainText(DAY_IN_WORDS);
  await expect(received).toContainText(TO_RECORD.amount);
  await expect(received.locator(".pill")).toHaveText("Received");
  await expect(invoices.filter({ hasText: TO_RETURN.number })).toHaveCount(0);
  await expectFitsBoth(sender, "the vendor's invoices");
});

// The photographs a run wrote are the two named above.
test("the run took the two photographs it names", () => {
  expect(taken).toEqual(NAMES);
});

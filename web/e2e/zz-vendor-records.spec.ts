import { expect, type Locator, type Page, test } from "@playwright/test";
import { associationPath, signInAsAdmin, watchRequests } from "./zz-staff";
import { chooseVendor, moneyText } from "./zz-vendor-choice";
import {
  associationName,
  dayInWords,
  hasLiability,
  linesOf,
  needingAttention,
  paidIn2025,
  recordLines,
  rowStates,
  STATE_WORDS,
  standingOn,
  THRESHOLD_2025,
  THRESHOLD_2026,
  vendorsByName,
  waitingBills,
} from "./zz-vendor-records-file";

// The vendors' records through the whole app and against the real server
// (docs/specs/v2-vendor-records.md, V2-31), in the world as the browser
// files of `web/e2e/` meet it: every vendor's records are loaded, and
// `assoc-001` alone has books. Which vendors need attention on a day, a
// vendor's rows and what `assoc-001` paid it in 2025 are worked out from
// the world's own files by zz-vendor-records-file.ts, and from nothing
// the product answers. The file's name puts it after the files that
// change the world, and it issues no command: no test here records
// anything, and the one confirmation it opens is cancelled.
const STATED_DAY = "2026-12-15";
// The two days on which every vendor an earlier browser file reads is in
// good standing: the day this piece was specified, and the last day
// before the cover of the world's vendors comes within thirty days.
const QUIET_DAYS = ["2026-11-28", "2030-12-01"];
const SMALL = { width: 390, height: 844 };
const NOT_REFUSED =
  "1 bill here is for a vendor that is not in good standing. The payment is not refused.";

/** The one <h1> of the page. */
function heading(page: Page, text: string): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name: text, exact: true, level: 1 });
}

/** The card of a vendor's page with that heading. */
function card(page: Page, name: string): Locator {
  return page.locator("div.table-card").filter({
    has: page.getByRole("heading", { name, exact: true, level: 2 }),
  });
}

/** The cells of each row of a table's body. */
async function bodyRows(table: Locator): Promise<string[][]> {
  return table
    .locator("tbody tr")
    .evaluateAll((rows) =>
      rows.map((row) =>
        Array.from(row.children, (cell) => (cell.textContent ?? "").trim()),
      ),
    );
}

/** The vendor of the five that stands in that state on the stated day. */
function theOne(state: keyof typeof STATE_WORDS) {
  const found = needingAttention(STATED_DAY).filter(
    (vendor) => vendor.state === state,
  );
  expect(found, state).toHaveLength(1);
  return found[0] as (typeof found)[number];
}

/** Open the list as of the stated day under "Needs attention", and from
 * it the page of the vendor of that name. */
async function openFromAttention(page: Page, name: string): Promise<void> {
  await page.goto(`/vendors?on=${STATED_DAY}&show=attention`);
  await expect(heading(page, "Vendors")).toBeVisible();
  await page
    .locator("table.vendors tbody tr")
    .getByRole("link", { name, exact: true })
    .click();
  await expect(page).toHaveURL(
    new RegExp(`/vendors/[0-9a-f-]{36}\\?on=${STATED_DAY}$`),
  );
  await expect(heading(page, name)).toBeVisible();
}

// protects=on a stated day the list of the vendors shows, under "Needs attention", exactly the vendors the world's records say are not in good standing, in the order of their names, each with the words of its state; and every vendor an earlier browser file reads is in good standing on the day this piece was specified and until December 2030, so that those files meet the pages they expect;
// fails_when=the list under "Needs attention" as of 2026-12-15 holds another vendor, misses one, is out of order or words a state otherwise than the rule worked out from vendor-records.jsonl gives; a vendor whose bill of `assoc-001` waits, other than the one with no tax form, or the vendor zz-vendor-choice.ts chooses, or one of the two it names, is not in good standing on 2026-11-28 or on 2030-12-01; the vendor with expired insurance is one of those two; or the page sends anything but the sign-in;
// no_claim=Chromium only; seed 1 at full scale; the rule is written out a second time in zz-vendor-records-file.ts and is not the product's.
test("the vendors that need attention on a stated day are those the world's records give", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  const lines = recordLines();
  const every = vendorsByName();
  expect(every).toHaveLength(122);
  expect(lines).toHaveLength(695);
  // Each has a certificate of general liability, and no line has an amount:
  // so no vendor of the world is in either of the two states that follow
  // from what the company requires.
  expect(every.filter((vendor) => !hasLiability(vendor.key, lines))).toEqual(
    [],
  );
  expect(lines.filter((line) => "each_occurrence_cents" in line)).toEqual([]);

  // On the stated day five vendors stand one in each of the five states
  // that are not good, and the other 117 are in good standing.
  const needing = needingAttention(STATED_DAY);
  expect(needing.map((vendor) => vendor.state).sort()).toEqual([
    "insurance_expired",
    "insurance_expiring",
    "license_expired",
    "license_expiring",
    "no_tax_form",
  ]);
  const noForm = theOne("no_tax_form");
  const expired = theOne("insurance_expired");

  // Every vendor that has a bill of `assoc-001` waiting is in good
  // standing on both quiet days, but for one, which has no tax form.
  const waiting = [...new Set(waitingBills().map((bill) => bill.vendor))];
  expect(waiting.length).toBeGreaterThan(10);
  for (const day of QUIET_DAYS) {
    expect(
      waiting.filter((vendor) => standingOn(vendor, day, lines) !== "good"),
      day,
    ).toEqual([noForm.key]);
    expect(
      needingAttention(day).map((vendor) => vendor.state),
      day,
    ).toEqual(
      day < "2026-12-05"
        ? ["no_tax_form", "license_expired", "insurance_expired"]
        : [
            "no_tax_form",
            "license_expired",
            "insurance_expired",
            "license_expired",
            "insurance_expired",
          ],
    );
  }
  // The vendor zz-vendor-choice.ts chooses, and the two whose bills an
  // earlier browser file changes, are in good standing on both days.
  const chosen = chooseVendor();
  for (const key of [
    chosen.key,
    chosen.vendorOfFirstOpenInvoice,
    chosen.firstVendorByKey,
  ]) {
    for (const day of [...QUIET_DAYS, STATED_DAY]) {
      expect(standingOn(key, day, lines), `${key} on ${day}`).toBe("good");
    }
  }
  // The vendor with expired insurance is neither of those two: a payment
  // an earlier file makes would be in its page's sum and not in the
  // helper's.
  expect([
    chosen.vendorOfFirstOpenInvoice,
    chosen.firstVendorByKey,
  ]).not.toContain(expired.key);

  await signInAsAdmin(page);
  await page.goto(`/vendors?on=${STATED_DAY}&show=attention`);
  await expect(heading(page, "Vendors")).toBeVisible();
  await expect(page.getByLabel("Show")).toHaveValue("attention");
  await expect(page.getByLabel("As of")).toHaveValue(STATED_DAY);
  const rows = page.locator("table.vendors tbody tr");
  await expect(rows).toHaveCount(needing.length);
  // Exactly those vendors, in the order of their names, each with its
  // words in an amber pill.
  await expect(rows.locator("td:first-child")).toHaveText(
    needing.map((vendor) => vendor.name),
  );
  await expect(rows.locator("td:nth-child(3)")).toHaveText(
    needing.map((vendor) => vendor.words),
  );
  await expect(rows.locator("td:nth-child(3) .pill")).toHaveCount(5);
  for (const pill of await rows.locator("td:nth-child(3) .pill").all()) {
    await expect(pill).toHaveClass("pill amber");
  }
  // Each name's link carries the day.
  for (const link of await rows.locator("td:first-child a").all()) {
    expect(await link.getAttribute("href")).toMatch(
      new RegExp(`^/vendors/[0-9a-f-]{36}\\?on=${STATED_DAY}$`),
    );
  }

  // All vendors as of that day: 50 at a time, and an empty cell under
  // Standing for a vendor in good standing.
  await page.getByLabel("Show").selectOption({ label: "All vendors" });
  await expect(page).toHaveURL(new RegExp(`/vendors\\?on=${STATED_DAY}$`));
  await expect(rows).toHaveCount(50);
  const firstFifty = every.slice(0, 50);
  await expect(rows.locator("td:first-child")).toHaveText(
    firstFifty.map((vendor) => vendor.name),
  );
  await expect(rows.locator("td:nth-child(3)")).toHaveText(
    firstFifty.map((vendor) => {
      const state = standingOn(vendor.key, STATED_DAY, lines);
      return state === "good" ? "" : STATE_WORDS[state];
    }),
  );
  await expect(page.getByRole("columnheader")).toHaveText([
    "Name",
    "Trade",
    "Standing",
    "Bills",
    "Billed",
    "Paid",
    "Unpaid",
  ]);
  await expect(page.getByText("Active", { exact: true })).toHaveCount(0);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=a vendor's page shows its standing on the day asked, what is on file for it with each day in words and each row's state, and what `assoc-001` paid it in 2025 against that year's threshold, as the world's files have them; a vendor in good standing reads so in plain words;
// fails_when=the standing, a row, a day or a state differs from what vendor-records.jsonl gives, the year 2025 has another row than `assoc-001`'s or another sum than the vendor's payments in events.jsonl, the verdict is not the comparison with 60,000 cents, the row of all associations carries a verdict, the threshold named is not the one of 2025, or the page sends anything but the sign-in;
// no_claim=Chromium only; two vendors, the one with expired insurance and the one zz-vendor-choice.ts chooses, each paid by `assoc-001` alone, since `make check` gives books to no other association before this file runs.
test("a vendor's page shows its records and its year as the world's files have them", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  const expired = theOne("insurance_expired");
  const own = linesOf(expired.key);
  const taylor = associationName();
  await signInAsAdmin(page);
  await openFromAttention(page, expired.name);

  // The standing in its place: an amber pill, and the day it is of.
  const status = page.locator("p.vendor-status");
  await expect(status.locator(".pill")).toHaveText(["Insurance expired"]);
  await expect(status.locator(".pill")).toHaveClass("pill amber");
  await expect(page.locator("p.vendor-standing-day")).toHaveText(
    `Standing as of ${dayInWords(STATED_DAY)}`,
  );

  // The tax form: received on its day, in words, and on file.
  const forms = own.filter((line) => line.record === "tax_form");
  expect(forms).toHaveLength(1);
  const formRows = await bodyRows(
    page.getByRole("table", { name: "Tax form", exact: true }),
  );
  expect(formRows).toHaveLength(1);
  expect([formRows[0]?.[0], formRows[0]?.[2]]).toEqual([
    dayInWords(forms[0]?.received_on ?? ""),
    "On file",
  ]);
  expect(formRows[0]?.[1]).toMatch(/^[A-Z][a-z]/);
  expect(formRows[0]?.[1]).not.toContain("_");

  // Its certificates: general liability first, then workers'
  // compensation, and in a kind the row recorded last first.
  const cover = rowStates(
    own.filter((line) => line.record === "insurance"),
    (row) => row.kind ?? "",
    STATED_DAY,
  );
  expect(cover.map((entry) => entry.state)).toContain("Expired");
  // The world's certificates hold no first day and no amount: those three
  // cells are empty, and nothing stands under a row.
  await expect(
    page
      .getByRole("table", { name: "Insurance", exact: true })
      .getByRole("columnheader"),
  ).toHaveText([
    "Cover",
    "Carrier",
    "Policy number",
    "Begins",
    "Expires",
    "Each occurrence",
    "In total",
    "State",
  ]);
  expect(
    await bodyRows(page.getByRole("table", { name: "Insurance", exact: true })),
  ).toEqual(
    cover.map(({ row, state }) => [
      row.kind === "general_liability"
        ? "General liability"
        : "Workers' compensation",
      row.carrier,
      row.policy_number,
      "",
      dayInWords(row.expires_on ?? ""),
      "",
      "",
      state,
    ]),
  );
  await expect(card(page, "Insurance").locator(".pill")).toHaveText(
    cover.flatMap(({ state }) => (state === "Expired" ? [state] : [])),
  );
  // Its licenses: one in force and an earlier one that is replaced.
  const licenses = rowStates(
    own.filter((line) => line.record === "license"),
    (row) => row.license_number ?? "",
    STATED_DAY,
  );
  expect(licenses.map((entry) => entry.state)).toEqual([
    "In force",
    "Replaced",
  ]);
  expect(
    await bodyRows(page.getByRole("table", { name: "Licenses", exact: true })),
  ).toEqual(
    licenses.map(({ row, state }) => [
      row.license_number,
      row.issued_by,
      dayInWords(row.expires_on ?? ""),
      state,
    ]),
  );
  await expect(card(page, "Licenses").locator(".pill")).toHaveCount(0);

  // The year 2025: one row, of `assoc-001`, with the sum of its payments
  // to the vendor through the day its replay went through.
  const paid = paidIn2025(expired.key);
  expect(paid).toBeGreaterThan(0);
  const years = card(page, "Payments by year");
  // The year's field stands above the card. The card's table is named by
  // "Payments by year", so the field is found by its role.
  await expect(
    page.getByRole("main").getByRole("combobox", { name: "Year", exact: true }),
  ).toHaveValue("2025");
  await expect(years.locator("p.year-threshold")).toHaveText(
    `Reporting threshold for payments made in 2025: ${moneyText(THRESHOLD_2025)} for each association that pays.`,
  );
  await expect(years.locator("p.year-note").first()).toHaveText(
    "Read in IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. April 2025). A setting: check it against the IRS's own text.",
  );
  const verdict = (cents: number) =>
    cents >= THRESHOLD_2025 ? "Reached" : "Not reached";
  expect(
    await bodyRows(
      page.getByRole("table", { name: "Payments by year", exact: true }),
    ),
  ).toEqual([
    [taylor, moneyText(paid), verdict(paid)],
    // The sum of the rows, with no verdict.
    ["All associations", moneyText(paid), ""],
  ]);
  await expect(years.locator("p.year-tax-form")).toHaveText(
    `Tax form: On file, received ${dayInWords(forms[0]?.received_on ?? "")}`,
  );
  await expect(years.locator("p.year-note").last()).toContainText(
    '"Reached" compares the two amounts and says nothing of whether a payment is to be reported.',
  );
  await expect(years.locator(".pill")).toHaveCount(0);

  // The vendor zz-vendor-choice.ts chooses: in good standing, in plain
  // words, and its row of 2025 reads "Reached". Its sum is the
  // threshold of 2025 or more and below that of 2026, so that a
  // threshold of the wrong year would show.
  const chosen = chooseVendor();
  const chosenPaid = paidIn2025(chosen.key);
  expect(chosenPaid).toBe(chosen.paidCents);
  expect(chosenPaid).toBeGreaterThanOrEqual(THRESHOLD_2025);
  expect(chosenPaid).toBeLessThan(THRESHOLD_2026);
  await page.goto(
    `/vendors?on=${STATED_DAY}&q=${encodeURIComponent(chosen.name)}`,
  );
  await page
    .locator("table.vendors tbody tr")
    .getByRole("link", { name: chosen.name, exact: true })
    .click();
  await expect(heading(page, chosen.name)).toBeVisible();
  await expect(page.locator("p.vendor-status")).toHaveText("In good standing");
  await expect(page.locator("p.vendor-status .pill")).toHaveCount(0);
  await expect(page.locator("p.vendor-standing-day")).toHaveText(
    `Standing as of ${dayInWords(STATED_DAY)}`,
  );
  expect(
    await bodyRows(
      page.getByRole("table", { name: "Payments by year", exact: true }),
    ),
  ).toEqual([
    [taylor, moneyText(chosenPaid), "Reached"],
    ["All associations", moneyText(chosenPaid), ""],
  ]);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=on the bills of `assoc-001` the row of the bill whose vendor has no tax form carries the mark after the vendor's name, on any day, and no other row of a vendor in good standing does; paying it opens the confirmation with the same mark and the line that the payment is not refused; and cancelling sends nothing;
// fails_when=the mark is missing from that row or stands on the first row of the list, the confirmation lacks the mark or the line, "Record payment" cannot be reached, or the page sends anything but the sign-in;
// no_claim=Chromium only; the bill is not paid here, since that would change what a later file reads; that a payment of such a bill is carried out is the server's tests'.
test("a bill of a vendor with no tax form carries the mark, and paying it is not refused", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  const noForm = theOne("no_tax_form");
  const lines = recordLines();
  // The vendor's bills of `assoc-001` that wait, and which of every
  // vendor's waiting bills is the list's first row.
  const waiting = waitingBills();
  const marked = waiting.filter((bill) => bill.vendor === noForm.key);
  expect(marked).toHaveLength(1);
  const bill = marked[0] as (typeof marked)[number];
  expect(bill.approved).toBe(true);
  // The mark is the same on any day: the vendor has no tax form at all.
  for (const day of ["2025-01-01", ...QUIET_DAYS, "9999-12-31"]) {
    expect(standingOn(noForm.key, day, lines)).toBe("no_tax_form");
  }

  await signInAsAdmin(page);
  const under = await associationPath(page);
  await page.goto(`${under}/bills`);
  await expect(heading(page, "Bills")).toBeVisible();
  const rows = page.locator("table.bills tbody tr");
  const row = rows.filter({ hasText: bill.invoiceNumber });
  await expect(row).toHaveCount(1);
  const vendorCell = row.locator("td").filter({
    has: page.getByRole("link", { name: noForm.name, exact: true }),
  });
  await expect(vendorCell).toHaveText(`${noForm.name} No tax form on file`);
  await expect(vendorCell.locator(".pill")).toHaveText(["No tax form on file"]);
  await expect(vendorCell.locator(".pill")).toHaveClass("pill amber");
  await expect(row).toContainText(dayInWords(bill.invoiceDate));
  await expect(row).toContainText(moneyText(bill.amountCents));
  // Every row whose vendor is in good standing today has no pill in its
  // vendor's cell: the first row among them holds two, the mark of its
  // due day and its status, in that order. No clock is set here: every
  // bill that waits is due on or before Apr 9, 2025, a day that is past
  // on every day this file can run, so the mark stands on any of them.
  await expect(rows.first().locator(".pill")).toHaveText([
    "Overdue",
    /^To (pay|approve)$/,
  ]);
  await expect(
    rows
      .first()
      .locator("td")
      .filter({ has: page.locator("a.row-link") })
      .locator(".pill"),
  ).toHaveCount(0);
  await expect(page.locator("table.bills td .row-link + .pill")).toHaveCount(1);
  // The mark stands under the name, at the name's edge, and widens
  // nothing: at this width the row's button stands inside the card, as
  // it does in a list with no mark.
  const name = await vendorCell.getByRole("link").boundingBox();
  const mark = await vendorCell.locator(".pill").boundingBox();
  expect(mark?.y ?? 0).toBeGreaterThanOrEqual(
    (name?.y ?? 0) + (name?.height ?? 0) - 1,
  );
  expect(Math.abs((mark?.x ?? 0) - (name?.x ?? -9))).toBeLessThan(1);
  const card = await page
    .locator("div.table-card")
    .filter({ has: page.locator("table.bills") })
    .boundingBox();
  const pay = await row
    .getByRole("button", { name: "Pay", exact: true })
    .boundingBox();
  expect(pay).not.toBeNull();
  expect((pay?.x ?? 0) + (pay?.width ?? 0)).toBeLessThanOrEqual(
    (card?.x ?? 0) + (card?.width ?? 0),
  );

  // Paying it: the confirmation carries the mark and the line, and the
  // payment is offered as for any bill.
  await row.getByRole("button", { name: "Pay", exact: true }).click();
  const confirmation = page.locator("section.confirmation");
  await expect(
    confirmation.getByRole("heading", { name: "Pay 1 bill", level: 2 }),
  ).toBeVisible();
  const first = confirmation
    .locator("table.confirmation-bills tbody tr td")
    .first();
  await expect(first).toHaveText(`${noForm.name} No tax form on file`);
  await expect(first.locator(".pill")).toHaveClass("pill amber");
  await expect(confirmation.locator("p.standing-note")).toHaveText(NOT_REFUSED);
  await expect(
    confirmation.getByRole("button", { name: "Record payment", exact: true }),
  ).toBeVisible();
  await confirmation
    .getByRole("button", { name: "Cancel", exact: true })
    .click();
  await expect(confirmation).toHaveCount(0);
  await expect(row).toHaveCount(1);

  expect(made).toEqual(["POST /api/auth/login"]);
});

type CardStyle = {
  overflowX: string;
  boxShadow: string;
  background: string;
  borderTop: string;
  radius: string;
};

/** What a browser makes of a card: how it overflows, and what it is drawn
 * with. */
function styleOf(element: Locator): Promise<CardStyle> {
  return element.evaluate((node) => {
    const style = getComputedStyle(node);
    return {
      overflowX: style.overflowX,
      boxShadow: style.boxShadow,
      background: style.backgroundColor,
      borderTop: style.borderTopWidth,
      radius: style.borderTopLeftRadius,
    };
  });
}

const NO_CARD: CardStyle = {
  overflowX: "visible",
  boxShadow: "none",
  background: "rgba(0, 0, 0, 0)",
  borderTop: "0px",
  radius: "0px",
};

// protects=a person can read the vendors that need attention and a vendor's records on a telephone, with a form open too: nothing is cut off sideways, and a wide table scrolls inside its card; and on paper the four new cards are no cards and neither a button that opens a form nor an open form is printed;
// fails_when=at 390 by 844 the document is wider than the window on the list or on a vendor's page, with a form open or not; under print media one of the four cards keeps a border, a ground, round corners, a shadow or its scrolling, or a button that opens a form or a form is shown; or the page sends anything but the sign-in;
// no_claim=Chromium only; one size of window; print is checked by the styles a browser computes under print media, not on paper; a form is opened and cancelled, and nothing is recorded.
test("the list and a vendor's page fit a small window, and the new cards are no cards on paper", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  const expired = theOne("insurance_expired");

  /** The document is no wider than the window. */
  async function expectNoSidewaysScroll(where: string) {
    const widths = await page.evaluate(() => ({
      document: document.documentElement.scrollWidth,
      window: window.innerWidth,
    }));
    expect(widths.window, where).toBe(SMALL.width);
    expect(widths.document, where).toBeLessThanOrEqual(widths.window);
  }

  await signInAsAdmin(page);
  await openFromAttention(page, expired.name);
  await page.goBack();
  await expect(page.locator("table.vendors tbody tr")).toHaveCount(5);
  await expectNoSidewaysScroll("the vendors that need attention");
  await page.goForward();
  await expect(heading(page, expired.name)).toBeVisible();
  await page.getByRole("table", { name: "Payments by year" }).waitFor();
  await expectNoSidewaysScroll("a vendor's page");
  // The table of its certificates is wider than the window: it scrolls
  // inside its card.
  expect(
    await card(page, "Insurance").evaluate(
      (element) => element.scrollWidth > element.clientWidth,
    ),
  ).toBe(true);
  // With each of the three forms open.
  const opening = [
    "Record a tax form",
    "Record a certificate",
    "Record a license",
  ];
  for (const words of opening) {
    await page.getByRole("button", { name: words, exact: true }).click();
  }
  await expect(page.locator("form.record-form")).toHaveCount(3);
  await expectNoSidewaysScroll("a vendor's page with its forms open");

  // On paper: the four new cards are no cards, and neither a form that is
  // open nor a button that opens one is printed.
  await page.setViewportSize({ width: 1440, height: 960 });
  const cards = page.locator("div.vendor-record");
  await expect(cards).toHaveCount(4);
  for (const one of await cards.all()) {
    const onScreen = await styleOf(one);
    expect(onScreen.boxShadow).not.toBe("none");
    expect(onScreen.radius).toBe("16px");
    expect(onScreen.overflowX).toBe("auto");
  }
  await page.emulateMedia({ media: "print" });
  for (const [index, one] of (await cards.all()).entries()) {
    expect(await styleOf(one), `card ${index}`).toEqual(NO_CARD);
  }
  await expect(page.locator("form.record-form")).toHaveCount(3);
  for (const form of await page.locator("form.record-form").all()) {
    await expect(form).toBeHidden();
  }
  // What prints is still there.
  await expect(
    page.getByRole("table", { name: "Insurance", exact: true }),
  ).toBeVisible();
  await expect(page.locator("p.vendor-standing-day")).toBeVisible();
  await page.emulateMedia({ media: "screen" });
  // With the forms closed, the buttons that open them are not printed
  // either.
  // A form that is closed is gone, so the first of those left is closed
  // until none is.
  for (let left = 3; left > 0; left -= 1) {
    await expect(page.locator("form.record-form")).toHaveCount(left);
    await page
      .locator("form.record-form")
      .first()
      .getByRole("button", { name: "Cancel", exact: true })
      .click();
  }
  await expect(page.locator("form.record-form")).toHaveCount(0);
  await expect(page.locator("p.record-actions")).toHaveCount(3);
  await page.emulateMedia({ media: "print" });
  for (const line of await page.locator("p.record-actions").all()) {
    await expect(line).toBeHidden();
  }
  await page.emulateMedia({ media: "screen" });

  expect(made).toEqual(["POST /api/auth/login"]);
});

import { readFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";
import { chooseVendor, moneyText } from "./zz-vendor-choice";

// The firm's vendors and one vendor's page, through the whole app and
// against the real server (docs/specs/m3-3-vendor-page.md, VP-10), in the
// world as `make check` leaves it. The vendor that is opened, and every
// figure its page is held to, come from the world's own files by
// zz-vendor-choice.ts. The file's name puts it after the files that change
// the world, and it issues no command.
const WORLD_FILE = "/repo/var/world/seed-1-full/world.json";
const SMALL = { width: 390, height: 844 };

function side(page: Page): Locator {
  return page.getByRole("navigation", { name: "Main", exact: true });
}

/** The one <h1> of the page. */
function heading(page: Page, text: string): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name: text, exact: true, level: 1 });
}

/** The card above the list that says what insurance is required
 * (docs/specs/v3-insurance-required.md). No file before the one that sets a
 * requirement meets one. */
function required(page: Page): Locator {
  return page.locator("section.insurance-required");
}
const NOTHING_REQUIRED =
  "No insurance requirement is set. No vendor is held to an amount.";

/** One of the four figures of a vendor's card, found by its label: the
 * figure itself and the small text under it. */
function figure(page: Page, label: string): { value: Locator; note: Locator } {
  const group = page.locator(".vendor-figures dl > div").filter({
    has: page.locator("dt", { hasText: new RegExp(`^${label}$`) }),
  });
  return {
    value: group.locator("dd").first(),
    note: group.locator("dd.figure-note"),
  };
}

/** A count of bills with its noun: "1 bill", and "0 bills" or "7 bills". */
function billsText(count: number): string {
  return count === 1 ? "1 bill" : `${count} bills`;
}

/** The names of the world's vendors, in the order of the list. */
function vendorNames(): string[] {
  const world: { vendors: { name: string }[] } = JSON.parse(
    readFileSync(WORLD_FILE, "utf8"),
  );
  return world.vendors
    .map((vendor) => vendor.name)
    .sort((left, right) => (left < right ? -1 : left > right ? 1 : 0));
}

/** Find a vendor in the list by its name, and open its page. */
async function openVendor(page: Page, name: string): Promise<void> {
  await page.getByLabel("Search vendors").fill(name);
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page).toHaveURL(/\/vendors\?q=/);
  const row = page.locator("table.vendors tbody tr").filter({
    has: page.getByRole("link", { name, exact: true }),
  });
  await expect(row).toHaveCount(1);
  await row.getByRole("link").click();
  await expect(page).toHaveURL(/\/vendors\/[0-9a-f-]{36}$/);
  await expect(heading(page, name)).toBeVisible();
}

// protects=a staff member finds a vendor from the side navigation, and its page says what the firm's associations were billed by it, paid and still owe, and how long payment takes, as the world's own events have it; a vendor's name on an association's bills page leads to the same kind of page;
// fails_when=the list is not 50 vendors at a time in the order of their names, the search does not find the vendor, a figure or a number of a small text differs from the one worked out from events.jsonl, the vendor has more or less than one association, a vendor's name on the bills page is not a link to its page, or the pages send anything but the sign-in;
// no_claim=Chromium only; one vendor, chosen so that no earlier browser file has changed its bills, with bills in one association, since `make check` gives books to `assoc-001` alone; the figures are worked out in zz-vendor-choice.ts.
test("an admin finds a vendor and reads its page against the world's files", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  const chosen = chooseVendor();
  // The vendor has a paid bill and one that waits, and is neither of the
  // two vendors whose bills an earlier browser file changes.
  expect(chosen.name).toBeTruthy();
  expect(chosen.paidCount).toBeGreaterThan(0);
  expect(chosen.approvedCount).toBeGreaterThan(0);
  expect(chosen.key).not.toBe(chosen.vendorOfFirstOpenInvoice);
  expect(chosen.key).not.toBe(chosen.firstVendorByKey);

  await signInAsAdmin(page);
  const under = await associationPath(page);

  // From Main: the list, 50 vendors at a time, in the order of their names.
  await side(page).getByRole("link", { name: "Vendors", exact: true }).click();
  await expect(page).toHaveURL(/\/vendors$/);
  await expect(heading(page, "Vendors")).toBeVisible();
  const rows = page.locator("table.vendors tbody tr");
  await expect(rows).toHaveCount(50);
  // Above the table, what insurance is required: nothing yet.
  await expect(required(page).getByText(NOTHING_REQUIRED)).toBeVisible();
  const above = await required(page).boundingBox();
  const table = await page.locator("table.vendors").boundingBox();
  expect((above?.y ?? 0) + (above?.height ?? 0)).toBeLessThanOrEqual(
    table?.y ?? 0,
  );
  await page.getByRole("button", { name: "Load more", exact: true }).click();
  await expect(rows).toHaveCount(100);
  const names = vendorNames();
  expect(names.length).toBeGreaterThan(100);
  await expect(rows.locator("td:first-child")).toHaveText(names.slice(0, 100));
  await expect(side(page).locator('a[aria-current="page"]')).toHaveText([
    "Vendors",
  ]);

  // The chosen vendor, found by its name: its row holds its figures.
  await page.getByLabel("Search vendors").fill(chosen.name);
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page).toHaveURL(/\/vendors\?q=/);
  const found = rows.filter({
    has: page.getByRole("link", { name: chosen.name, exact: true }),
  });
  await expect(found).toHaveCount(1);
  await expect(found.locator("td")).toHaveText([
    chosen.name,
    /.+/,
    "",
    String(chosen.billCount),
    moneyText(chosen.billedCents),
    moneyText(chosen.paidCents),
    moneyText(chosen.waitingCents),
  ]);

  // Its page: the name as the title, Vendors marked, and no tabs.
  await found.getByRole("link").click();
  await expect(page).toHaveURL(/\/vendors\/[0-9a-f-]{36}$/);
  await expect(heading(page, chosen.name)).toBeVisible();
  await expect(side(page).locator('a[aria-current="page"]')).toHaveText([
    "Vendors",
  ]);
  await expect(
    page.getByRole("navigation", { name: "Association", exact: true }),
  ).toHaveCount(0);

  // The four figures, and the numbers in the four small texts, are those
  // worked out from the events.
  await expect(figure(page, "Billed").value).toHaveText(
    moneyText(chosen.billedCents),
  );
  await expect(figure(page, "Billed").note).toHaveText(
    chosen.billCount === 1 ? "1 bill" : `${chosen.billCount} bills`,
  );
  await expect(figure(page, "Paid").value).toHaveText(
    moneyText(chosen.paidCents),
  );
  await expect(figure(page, "Paid").note).toHaveText(
    billsText(chosen.paidCount),
  );
  await expect(figure(page, "Unpaid").value).toHaveText(
    moneyText(chosen.waitingCents),
  );
  await expect(figure(page, "Unpaid").note).toHaveText(
    `${billsText(chosen.openCount)} to approve, ${billsText(chosen.approvedCount)} to pay`,
  );
  await expect(figure(page, "Days to pay").value).toHaveText(
    String(chosen.daysToPay),
  );
  await expect(figure(page, "Days to pay").note).toHaveText(
    chosen.paidCount === 1
      ? "average of 1 paid bill"
      : `average of ${chosen.paidCount} paid bills`,
  );

  // One row under By association: `assoc-001`, the one association with
  // books, with a link to its bills page. The bills are as many as were
  // counted.
  const byAssociation = page.getByRole("table", { name: "By association" });
  await expect(byAssociation.locator("tbody tr")).toHaveCount(1);
  const association = byAssociation.getByRole("link", {
    name: associationName(),
    exact: true,
  });
  await expect(association).toHaveAttribute("href", `${under}/bills`);
  await expect(
    page.getByRole("table", { name: "Bills", exact: true }).locator("tbody tr"),
  ).toHaveCount(chosen.billCount);

  // The bills page of `assoc-001`: a vendor's name there opens that
  // vendor's page.
  await association.click();
  await expect(page).toHaveURL(new RegExp(`${under}/bills$`));
  await expect(heading(page, "Bills")).toBeVisible();
  // The vendor's cell is the third: a tick and the invoice date stand
  // before it.
  const vendor = page
    .locator("table.bills tbody tr")
    .first()
    .locator("td")
    .nth(2)
    .getByRole("link");
  await expect(vendor).toBeVisible();
  const name = (await vendor.textContent()) ?? "";
  const address = (await vendor.getAttribute("href")) ?? "";
  expect(name).not.toBe("");
  expect(address).toMatch(/^\/vendors\/[0-9a-f-]{36}$/);
  await vendor.click();
  await expect(page).toHaveURL(new RegExp(`${address}$`));
  await expect(heading(page, name)).toBeVisible();
  await expect(figure(page, "Billed").value).toHaveText(/^[0-9,]+\.[0-9]{2}$/);

  // Nothing was sent but the sign-in: no command, and nothing else.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=a person can read the vendors and a vendor's page on a telephone: nothing is cut off sideways, and a wide table scrolls inside its card;
// fails_when=at 390 by 844 the document is wider than the window on the list or on a vendor's page;
// no_claim=Chromium only; one size of window; one vendor, the one zz-vendor-choice.ts chooses.
test("at 390 by 844 the vendors and a vendor's page fit the window", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  const chosen = chooseVendor();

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
  await page.goto("/vendors");
  await expect(heading(page, "Vendors")).toBeVisible();
  await expect(page.locator("table.vendors tbody tr")).toHaveCount(50);
  await expect(required(page).getByText(NOTHING_REQUIRED)).toBeVisible();
  await expectNoSidewaysScroll("the vendors");
  // The table is wider than the window: it scrolls inside its card.
  expect(
    await page
      .locator(".table-card")
      .first()
      .evaluate((element) => element.scrollWidth > element.clientWidth),
  ).toBe(true);

  await openVendor(page, chosen.name);
  await page.getByRole("table", { name: "By association" }).waitFor();
  await page.getByRole("table", { name: "By month" }).waitFor();
  await expect(
    page.getByRole("table", { name: "Bills", exact: true }).locator("tbody tr"),
  ).toHaveCount(chosen.billCount);
  await expect(page.locator(".vendor-figures")).toBeVisible();
  await expectNoSidewaysScroll("a vendor's page");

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
function styleOf(card: Locator): Promise<CardStyle> {
  return card.evaluate((element) => {
    const style = getComputedStyle(element);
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

/** Under print media: no navigation, and `main` as wide as the page. */
async function expectPaper(page: Page, where: string) {
  await expect(page.locator("header.app-header"), where).toBeHidden();
  await expect(page.getByRole("navigation"), where).toHaveCount(0);
  const main = await page.getByRole("main").evaluate((element) => {
    const box = element.getBoundingClientRect();
    return {
      left: box.left,
      width: box.width,
      page: document.documentElement.clientWidth,
    };
  });
  expect(main.left, where).toBe(0);
  expect(main.width, where).toBe(main.page);
}

// protects=on paper the vendors and a vendor's page have no navigation and fill the paper, no card is a card and nothing scrolls, so that a wide table is not cut off, and the card of what insurance is required is left out;
// fails_when=under print media the side navigation or the card of what is required shows, `main` is narrower than the page, or the search, the four figures or the card of a table keeps a border, a ground, round corners, a shadow or its scrolling;
// no_claim=Chromium only; print is checked by the styles a browser computes under print media, not on paper. Found by a deliberate break that no test caught.
test("on paper the vendors and a vendor's page have no navigation and no card", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  const chosen = chooseVendor();
  await signInAsAdmin(page);

  // The list. On a screen the search and the table's card are cards, and
  // the card scrolls sideways when its table is too wide.
  await page.goto("/vendors");
  await expect(page.locator("table.vendors tbody tr")).toHaveCount(50);
  const search = page.locator("form.vendor-search");
  const list = page.locator(".table-card");
  await expect(list).toHaveCount(1);
  await expect(required(page).getByText(NOTHING_REQUIRED)).toBeVisible();
  for (const card of [search, list]) {
    const onScreen = await styleOf(card);
    expect(onScreen.boxShadow).not.toBe("none");
    expect(onScreen.background).toBe("rgb(255, 255, 255)");
    expect(onScreen.borderTop).toBe("1px");
    expect(onScreen.radius).toBe("16px");
  }
  expect((await styleOf(list)).overflowX).toBe("auto");
  await page.emulateMedia({ media: "print" });
  await expectPaper(page, "the vendors");
  await expect(required(page)).toBeHidden();
  expect(await styleOf(search), "the search").toEqual(NO_CARD);
  expect(await styleOf(list), "the list").toEqual(NO_CARD);
  await page.emulateMedia({ media: "screen" });

  // A vendor's page: the four figures and its seven cards, the four of
  // what is on file and of the year's payments and the three of its bills.
  await openVendor(page, chosen.name);
  await expect(
    page.getByRole("table", { name: "Bills", exact: true }).locator("tbody tr"),
  ).toHaveCount(chosen.billCount);
  const figures = page.locator(".vendor-figures");
  const cards = page.locator(".table-card");
  await expect(cards).toHaveCount(7);
  expect((await styleOf(figures)).boxShadow).not.toBe("none");
  expect((await styleOf(figures)).radius).toBe("16px");
  await page.emulateMedia({ media: "print" });
  await expectPaper(page, "a vendor's page");
  expect(await styleOf(figures), "the four figures").toEqual(NO_CARD);
  for (let index = 0; index < 7; index += 1) {
    expect(await styleOf(cards.nth(index)), `card ${index}`).toEqual(NO_CARD);
  }
  // What prints is still there.
  await expect(figures).toBeVisible();
  await expect(heading(page, chosen.name)).toBeVisible();
  await expect(page.getByRole("table", { name: "By month" })).toBeVisible();
  await page.emulateMedia({ media: "screen" });
  await expect(page.locator("header.app-header")).toBeVisible();

  expect(made).toEqual(["POST /api/auth/login"]);
});

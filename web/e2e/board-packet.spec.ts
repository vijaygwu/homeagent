import { readFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { labelOf, labelPattern } from "./zz-names-file";

// The synthetic company at full scale for seed 1, after
// scripts/check_month_close.sh has replayed January and February 2025 for
// `assoc-001`, adopted the world's budget for 2025, reconciled both of its
// bank accounts for both months and closed them. The test makes three
// packets for February, and a packet cannot be removed: like the other
// browser tests it passes once for each database `make check` builds.
const MANAGER_EMAIL = "manager1@example.com";
const WORLD_FILE = "/repo/var/world/seed-1-full/world.json";
const ASSOCIATION_KEY = "assoc-001";
const NOTE =
  "Dues are coming in on time.\nThe reserve transfer was made on the 25th.";

// The figures of `assoc-001` for February 2025, copied from "What the
// founder should see" in docs/specs/m3-2-board-packet.md. They were worked
// out from world.json and events.jsonl apart from the product.
const SUMMARY_BY_FUND = [
  ["", "Operating fund", "Reserve fund"],
  ["Cash", "264,032.93", "831,682.94"],
  ["Result of the month", "9,177.64", "26,209.70"],
  ["Result of the year so far", "18,355.28", "29,418.94"],
  ["Budgeted result of the year so far", "18,354.88", "28,623.56"],
  ["Fund balance", "159,931.28", "831,682.94"],
];
const SUMMARY_OF_THE_REST = [
  ["Units that owe", "5"],
  ["Owed by owners", "1,735.00"],
  ["Owed by owners over 90 days", "0.00"],
  ["Units in credit", "193"],
  ["Paid ahead by owners", "66,971.00"],
  ["Vendors owed", "25"],
  ["Owed to vendors", "38,865.65"],
  ["Owed to vendors over 90 days", "0.00"],
  ["Payments made", "38"],
  ["Total of payments", "62,817.82"],
  ["Bank accounts reconciled", "2"],
];
const PAYMENT_LINES = [
  "Operating fund: 37 payments, 57,725.41",
  "Reserve fund: 1 payment, 5,092.41",
  "All funds: 38 payments, 62,817.82",
];
// Each bank account's statement closing balance, from the same section,
// with the other three figures of its reconciliation, which are those of
// docs/specs/m1-7-bank-reconciliation.md for February.
const BANK = [
  {
    name: "Operating account",
    fund: "Fund: Operating fund",
    rows: [
      ["Statement closing balance", "263,276.34"],
      ["Deposits in transit", "12,492.00"],
      ["Outstanding payments", "11,735.41"],
      ["Books' balance", "264,032.93"],
    ],
  },
  {
    name: "Reserve account",
    fund: "Fund: Reserve fund",
    rows: [
      ["Statement closing balance", "836,775.35"],
      ["Deposits in transit", "0.00"],
      ["Outstanding payments", "5,092.41"],
      ["Books' balance", "831,682.94"],
    ],
  },
];
// The seven sections that start a new page on paper.
const PAGED_SECTIONS = [
  "Summary",
  "Balance sheet",
  "Income statement against the budget",
  "Owners who owe",
  "Unpaid bills",
  "Bank reconciliations",
  "Payments made",
];

type World = {
  company: { name: string };
  associations: { key: string; name: string }[];
};

function readWorld(): World {
  return JSON.parse(readFileSync(WORLD_FILE, "utf8"));
}

/** A section of the packet: a region named by its heading. */
function section(page: Page, name: string): Locator {
  return page.getByRole("region", { name, exact: true });
}

/** The rows of a table, each as the texts of its cells. */
async function rowsOf(table: Locator): Promise<string[][]> {
  return table
    .locator("tr")
    .evaluateAll((rows) =>
      rows.map((row) =>
        Array.from(row.children).map((cell) => cell.textContent ?? ""),
      ),
    );
}

/** Make a packet for February 2025 from the list page, with that note. The
 * form waits behind its button, which is pressed first. `version` is what
 * the open form says of the version it would make, or null where February
 * has no packet yet and it says nothing of one. */
async function makePacket(page: Page, note: string, version: string | null) {
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/board-packets$/);
  await page
    .getByRole("button", { name: "Make a packet", exact: true })
    .click();
  await page.getByLabel("Month").selectOption({ label: "February 2025" });
  const sentence = page.locator(".packet-form .packet-version");
  if (version === null) {
    await expect(sentence).toHaveCount(0);
  } else {
    await expect(sentence).toHaveText(version);
  }
  await page.getByLabel("Manager's note (optional)").fill(note);
  await page.getByRole("button", { name: "Make packet" }).click();
  await expect(page).toHaveURL(
    /\/associations\/[0-9a-f-]{36}\/board-packets\/[0-9a-f-]{36}$/,
  );
}

/** The four things of the page that are not printed. */
function notPrinted(page: Page): Locator[] {
  return [
    page.locator("header.app-header"),
    page.locator(".board-packet p.page-links"),
    page.getByRole("button", { name: "Print", exact: true }),
    page.getByText("A newer version of this packet exists."),
  ];
}

// protects=a manager makes, reads and prints a packet of a closed month in a real browser;
// fails_when=any step of P2-14 or P2-16 fails;
// no_claim=Chromium only; print is checked by styles, not on paper.
test("a manager makes three packets of a closed month, reads one and prints it", async ({
  page,
}) => {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  const world = readWorld();
  const name =
    world.associations.find((entry) => entry.key === ASSOCIATION_KEY)?.name ??
    "";
  expect(name).toBeTruthy();
  expect(world.company.name).toBeTruthy();

  // Sign in as the manager.
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);

  // Follow the association's name on the row that holds it, and then the
  // tab "Packets".
  const row = page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
  await expect(row).toHaveCount(1);
  await row.getByRole("link", { name, exact: true }).click();
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Board packets", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Board packets" }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  // The two closed months have no packet yet, so the table lists them, the
  // latest first, each with "No packet yet", and the sentence the page has
  // for an association with no closed month is not shown.
  await expect(
    page.getByRole("table", { name: "Board packets" }).locator("tbody tr"),
  ).toHaveCount(2);
  expect(
    (await rowsOf(page.getByRole("table", { name: "Board packets" }))).slice(1),
  ).toEqual([
    ["February 2025", "No packet yet"],
    ["January 2025", "No packet yet"],
  ]);
  await expect(page.getByText("No packet yet.", { exact: true })).toHaveCount(
    0,
  );
  // January's drafted report waits when this file runs: the line that says
  // so stands above the button, with its link to that month's draft. It is
  // the one place a browser meets that line in the world.
  const waits = page.getByRole("main").locator("p.waiting-note");
  await expect(waits).toHaveCount(1);
  await expect(waits).toContainText("A drafted report waits for a decision.");
  await expect(
    waits.getByRole("link", {
      name: "Read the draft of January 2025",
      exact: true,
    }),
  ).toHaveAttribute("href", /\/board-packets\/reports\?period=2025-01$/);
  const lineBox = await waits.boundingBox();
  const buttonBox = await page
    .getByRole("button", { name: "Make a packet", exact: true })
    .boundingBox();
  expect(lineBox?.y ?? Number.POSITIVE_INFINITY).toBeLessThan(
    buttonBox?.y ?? 0,
  );
  // The form waits behind its button. Opened, it has the keyboard's place
  // in Month, offers the two closed months, the latest first, and says
  // nothing of a version: no packet is made yet. "Cancel" closes it, and
  // the keyboard's place is on the button again.
  const open = page.getByRole("button", { name: "Make a packet", exact: true });
  await expect(page.getByLabel("Month")).toHaveCount(0);
  await open.click();
  await expect(page.getByLabel("Month")).toBeFocused();
  await expect(page.getByLabel("Month").locator("option")).toHaveText([
    "February 2025",
    "January 2025",
  ]);
  await expect(page.locator(".packet-version")).toHaveCount(0);
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(page.getByLabel("Month")).toHaveCount(0);
  await expect(open).toBeFocused();

  // Version 1: February 2025, with a note of two lines. The form says
  // nothing of a version.
  await makePacket(page, NOTE, null);
  const cover = page.locator(".board-packet .packet-cover");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
  await expect(cover.getByText("February 2025", { exact: true })).toBeVisible();
  await expect(
    cover.getByText("Version 1 of 1", { exact: true }),
  ).toBeVisible();
  await expect(
    cover.getByText(
      new RegExp(
        `^Prepared on \\d{4}-\\d{2}-\\d{2} by ${labelPattern(MANAGER_EMAIL)}$`,
      ),
    ),
  ).toBeVisible();
  await expect(
    cover.getByText(world.company.name, { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("A newer version of this packet exists."),
  ).toHaveCount(0);
  // The note, with its line break kept by the style sheet.
  const note = section(page, "Manager's note").locator(".packet-note");
  await expect(note).toHaveText(NOTE, { useInnerText: false });
  expect(await note.evaluate((element) => element.textContent)).toBe(NOTE);
  expect(
    await note.evaluate((element) => getComputedStyle(element).whiteSpace),
  ).toBe("pre-wrap");

  // The summary: every figure of "What the founder should see".
  const summary = section(page, "Summary");
  expect(
    await rowsOf(summary.getByRole("table", { name: "Summary by fund" })),
  ).toEqual(SUMMARY_BY_FUND);
  expect(
    await rowsOf(
      summary.getByRole("table", {
        name: "Summary of owners, vendors, payments and bank",
      }),
    ),
  ).toEqual(SUMMARY_OF_THE_REST);

  // The balance sheet: two tables, each in balance.
  const balanceSheet = section(page, "Balance sheet");
  await expect(balanceSheet.getByRole("table")).toHaveCount(2);
  await expect(
    balanceSheet.getByText("In balance", { exact: true }),
  ).toHaveCount(2);
  for (const [fund, cash] of [
    ["Operating fund", "264,032.93"],
    ["Reserve fund", "831,682.94"],
  ]) {
    await expect(
      balanceSheet
        .getByRole("table", { name: fund, exact: true })
        .locator("tbody tr")
        .nth(1)
        .locator("td")
        .last(),
    ).toHaveText(cash ?? "");
  }

  // Owners who owe: the five units that owe, and what the 193 in credit
  // have paid ahead in one line.
  const owners = section(page, "Owners who owe");
  await expect(
    owners.getByText("Units that owe: 5. Units in credit: 193."),
  ).toBeVisible();
  await expect(
    owners
      .getByRole("table", { name: "Owners' balances by age" })
      .locator("tbody tr"),
  ).toHaveCount(5);
  await expect(
    owners.getByText("Paid ahead by units in credit: 66,971.00", {
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    owners.getByText("Agrees with the books", { exact: true }),
  ).toBeVisible();

  // Bank reconciliations: two accounts, each in balance and reconciled by
  // the system actor, which is who reconciles in check_month_close.sh.
  const bank = section(page, "Bank reconciliations");
  await expect(bank.getByRole("heading", { level: 3 })).toHaveText(
    BANK.map((account) => account.name),
  );
  for (const account of BANK) {
    const part = bank.getByRole("region", { name: account.name, exact: true });
    await expect(part.getByText(account.fund, { exact: true })).toBeVisible();
    expect(
      await rowsOf(part.getByRole("table", { name: account.name })),
    ).toEqual(account.rows);
    await expect(part.getByText("In balance", { exact: true })).toBeVisible();
    await expect(
      part.getByText(/^Reconciled on \d{4}-\d{2}-\d{2} by The system$/),
    ).toBeVisible();
  }

  // Payments made: 38 rows, and a line for each fund and for all.
  const payments = section(page, "Payments made");
  const paymentRows = payments
    .getByRole("table", { name: "Payments made" })
    .locator("tbody tr");
  await expect(paymentRows).toHaveCount(38);
  for (const line of PAYMENT_LINES) {
    await expect(payments.getByText(line, { exact: true })).toBeVisible();
  }
  await expect(page.getByRole("alert")).toHaveCount(0);

  // Version 2, with the same note.
  await page
    .getByRole("main")
    .getByRole("link", { name: "Board packets", exact: true })
    .click();
  await expect(
    page.getByRole("table", { name: "Board packets" }),
  ).toBeVisible();
  await makePacket(
    page,
    NOTE,
    "February 2025 already has version 1. This makes version 2.",
  );
  await expect(
    cover.getByText("Version 2 of 2", { exact: true }),
  ).toBeVisible();
  await expect(section(page, "Manager's note")).toBeVisible();

  // Version 3, with no note: the section is not there.
  await page
    .getByRole("main")
    .getByRole("link", { name: "Board packets", exact: true })
    .click();
  await expect(
    page.getByRole("table", { name: "Board packets" }),
  ).toBeVisible();
  await makePacket(
    page,
    "",
    "February 2025 already has version 2. This makes version 3.",
  );
  await expect(
    cover.getByText("Version 3 of 3", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Manager's note")).toHaveCount(0);
  await expect(section(page, "Summary")).toBeVisible();
  const latest = page.url();

  // The list holds the three, the highest version first. Open version 1.
  await page
    .getByRole("main")
    .getByRole("link", { name: "Board packets", exact: true })
    .click();
  const listed = page
    .getByRole("table", { name: "Board packets" })
    .locator("tbody tr");
  // Four rows: the three packets of February, and under them January,
  // which is closed and has no packet yet.
  await expect(listed).toHaveCount(4);
  const listedRows = (
    await rowsOf(page.getByRole("table", { name: "Board packets" }))
  ).slice(1);
  expect(
    listedRows
      .slice(0, 3)
      .map((cells) => [cells[0], cells[1], cells[3], cells[4]]),
  ).toEqual([
    ["February 2025", "3", labelOf(MANAGER_EMAIL), ""],
    ["February 2025", "2", labelOf(MANAGER_EMAIL), "With a note"],
    ["February 2025", "1", labelOf(MANAGER_EMAIL), "With a note"],
  ]);
  expect(listedRows[3]).toEqual(["January 2025", "No packet yet"]);
  await listed.nth(2).getByRole("link", { name: "February 2025" }).click();
  await expect(
    cover.getByText("Version 1 of 3", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("A newer version of this packet exists."),
  ).toBeVisible();

  // P2-14, on version 1. On screen the header, the page's links, the Print
  // button and the line about a newer version are there.
  for (const part of notPrinted(page)) {
    await expect(part).toBeVisible();
  }
  // The link back to the packets and the one to the latest version.
  const links = page.locator(".board-packet a");
  expect(await links.count()).toBeGreaterThanOrEqual(2);
  const breakBefore = (name: string) =>
    section(page, name)
      .locator("h2")
      .evaluate((heading) => getComputedStyle(heading).breakBefore);
  const firstPayment = paymentRows.first();
  expect(await breakBefore("Summary")).toBe("auto");

  // On paper none of the four is, and nothing that prints is a link.
  await page.emulateMedia({ media: "print" });
  for (const part of notPrinted(page)) {
    await expect(part).toBeHidden();
  }
  for (const link of await links.all()) {
    await expect(link).toBeHidden();
  }
  // Each section from the summary on starts a new page; the note follows
  // the cover. A row of a table is not cut in two.
  for (const name of PAGED_SECTIONS) {
    expect(await breakBefore(name), name).toBe("page");
  }
  expect(await breakBefore("Manager's note")).not.toBe("page");
  expect(
    await firstPayment.evaluate((row) => getComputedStyle(row).breakInside),
  ).toBe("avoid");
  // What prints is still there: the cover, the note and the tables.
  await expect(
    cover.getByText("Version 1 of 3", { exact: true }),
  ).toBeVisible();
  await expect(note).toBeVisible();
  await expect(firstPayment).toBeVisible();

  // Back on screen the four are there again.
  await page.emulateMedia({ media: "screen" });
  for (const part of notPrinted(page)) {
    await expect(part).toBeVisible();
  }

  // "Open the latest version" opens version 3.
  await page.getByRole("link", { name: "Open the latest version" }).click();
  await expect(page).toHaveURL(latest);
  await expect(
    cover.getByText("Version 3 of 3", { exact: true }),
  ).toBeVisible();

  // Last: the statements page under print media. Its header is not
  // printed, and it has no line of links and no link to print: the tabs
  // of the association, the side navigation, the tabs of the statements
  // and the links of the month are not printed. Nor is the page's title:
  // the heading that is printed is the statement's own.
  const statements = latest.replace(/\/board-packets\/.*$/, "/statements");
  await page.emulateMedia({ media: "print" });
  await page.goto(statements);
  await expect(
    page.getByRole("heading", { level: 2, name: "Balance sheet", exact: true }),
  ).toBeVisible();
  await expect(page.locator("main h1")).toHaveText("Statements");
  await expect(page.locator("main h1")).toBeHidden();
  await expect(page.locator("header.app-header")).toBeHidden();
  await expect(page.locator("p.page-links")).toHaveCount(0);
  await expect(page.getByRole("main").getByRole("link")).toHaveCount(0);
});

import { readFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { labelOf, labelPattern } from "./zz-names-file";

// The synthetic company at full scale for seed 1, after
// scripts/check_month_close.sh has closed January and February 2025 of
// `assoc-001` with the budget of 2025 adopted, and
// scripts/check_board_report.sh has drafted the manager's report of its
// January with the stand-in model, which calls nothing: a draft that waits,
// with a pending proposal of that month's board packet. Its name puts this
// file after board-packet.spec.ts, which makes three packets of February
// and none of January. The test makes January's packet with a changed
// report, and a packet cannot be removed: like the other browser tests it
// passes once for each database `make check` builds.
const MANAGER_EMAIL = "manager1@example.com";
const WORLD_FILE = "/repo/var/world/seed-1-full/world.json";
const ASSOCIATION_KEY = "assoc-001";
const MONTH = "January 2025";
// An amount as the trial balance and the month's sheet both write it.
const AMOUNT = /^\d{1,3}(,\d{3})*\.\d{2}$/;
// The report as the manager changes it, of two lines.
const CHANGED =
  "The books of January are closed and both bank accounts agree.\n" +
  "The board is asked to look at the bills that wait.";

type World = { associations: { key: string; name: string }[] };

/** The name of `assoc-001`, from the world file the loader loaded. */
function associationName(): string {
  const world: World = JSON.parse(readFileSync(WORLD_FILE, "utf8"));
  return (
    world.associations.find((entry) => entry.key === ASSOCIATION_KEY)?.name ??
    ""
  );
}

/** The closing balance the trial balance shows for one account of a fund:
 * the sixth cell of the account's row, its closing debit. */
async function closingDebit(
  page: Page,
  fund: string,
  account: string,
): Promise<string> {
  const row = page
    .getByRole("table", { name: fund })
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name: account, exact: true }) });
  await expect(row).toHaveCount(1);
  const amount = (await row.locator("td").nth(5).textContent()) ?? "";
  expect(amount, `${account} has a closing balance`).toMatch(AMOUNT);
  return amount;
}

/** The card of the one draft: a region named by its month. */
function draftCard(page: Page): Locator {
  return page.getByRole("region", { name: MONTH, exact: true });
}

// protects=a manager reads the report the agent drafted for a closed month in a real browser, with the cash the books show, changes it, and makes the month's packet with the changed report;
// fails_when=the draft is not waiting, its kinds are not in the plan's order, its cash statement does not hold the two amounts of the trial balance, the two commands are not sent in order, the packet does not carry the changed note, the draft does not read "Not used", or January has another number of packets than one;
// no_claim=Chromium only; the stand-in model, which is a fixed sentence for each kind; one association and one month.
test("a manager changes a drafted report and makes the packet with it", async ({
  page,
}) => {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  const name = associationName();
  expect(name, "assoc-001 is in world.json").toBeTruthy();
  const posted: string[] = [];
  page.on("request", (request) => {
    const command = /\/api\/commands\/([a-z_]+)$/.exec(request.url());
    if (request.method() === "POST" && command) {
      posted.push(command[1] ?? "");
    }
  });

  // Sign in as the manager the world assigns the association.
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);

  // First, what the books say: the January 2025 trial balance, opened at
  // its own address, and on it the closing balance of each cash account.
  const row = page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
  await expect(row).toHaveCount(1);
  // The name is the row's link, and leads to the trial balance.
  const trialBalance =
    (await row.getByRole("link", { name, exact: true }).getAttribute("href")) ??
    "";
  expect(trialBalance).toMatch(
    /^\/associations\/[0-9a-f-]{36}\/trial-balance$/,
  );
  await page.goto(`${trialBalance}?period=2025-01`);
  await expect(page.getByLabel("Month")).toHaveValue("2025-01");
  await expect(page.getByText("Closed", { exact: true })).toBeVisible();
  const operatingCash = await closingDebit(
    page,
    "Operating fund",
    "Operating cash",
  );
  const reserveCash = await closingDebit(page, "Reserve fund", "Reserve cash");

  // Open "Packets", by the association's tab, and follow "Drafted reports".
  await page
    .getByRole("navigation", { name: "Association" })
    .getByRole("link", { name: "Board packets", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Board packets" }),
  ).toBeVisible();
  const main = page.getByRole("main");
  await main
    .getByRole("link", { name: "Drafted reports", exact: true })
    .click();
  await expect(page).toHaveURL(
    /\/associations\/[0-9a-f-]{36}\/board-packets\/reports$/,
  );
  await expect(
    page.getByRole("heading", { level: 1, name: "Drafted reports" }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();

  // One draft, of January 2025, and it waits.
  await expect(page.locator("section.report-draft")).toHaveCount(1);
  const card = draftCard(page);
  await expect(card).toBeVisible();
  await expect(card.locator(".report-head .pill")).toHaveText("To decide");

  // Its kinds, in the plan's order: cash first, then the result, then up
  // to three accounts over their budget, the owners, and last the bills
  // that wait.
  const statements = card.locator(".report-statement");
  const kinds = await statements.locator("h4").allTextContents();
  expect(kinds.length).toBeGreaterThanOrEqual(4);
  expect(kinds.length).toBeLessThanOrEqual(7);
  expect(kinds[0]).toBe("Cash");
  expect(kinds[1]).toBe("Result");
  expect(kinds.at(-2)).toBe("Owners");
  expect(kinds.at(-1)).toBe("Bills waiting");
  expect(new Set(kinds.slice(2, -2))).toEqual(
    new Set(kinds.length > 4 ? ["Over budget"] : []),
  );

  // The cash statement holds the two amounts the trial balance shows, in
  // its sentence and in what the sentence rests on.
  const cash = statements.first();
  await expect(cash.locator(".statement-text")).toContainText(operatingCash);
  await expect(cash.locator(".statement-text")).toContainText(reserveCash);
  await expect(cash.locator(".statement-rests dd")).toHaveText([
    operatingCash,
    reserveCash,
  ]);

  // The manager is offered the three ways on.
  await expect(card.getByRole("button")).toHaveText([
    "Make packet as drafted",
    "Change the report",
    "Reject",
  ]);
  await expect(page.getByRole("alert")).toHaveCount(0);

  // Change the report: the note is the draft's, and holds the cash
  // statement. Make the packet with the changed one.
  await card.getByRole("button", { name: "Change the report" }).click();
  const note = card.getByLabel("Manager's note");
  await expect(note).toHaveValue(new RegExp(operatingCash.replace(".", "\\.")));
  await note.fill(CHANGED);
  await card.getByRole("button", { name: "Make packet with changes" }).click();

  // The draft was not used, and nothing more can be done with it.
  await expect(card.locator(".report-head .pill")).toHaveText("Not used");
  await expect(card.getByRole("button")).toHaveCount(0);
  await expect(page.getByRole("alert")).toHaveCount(0);
  // The two commands, in that order: the packet, then the rejection.
  expect(posted).toEqual(["make_board_packet", "reject_proposal"]);

  // The packet that was made: January 2025, version 1, with the changed
  // note, its line break kept.
  await card.getByRole("link", { name: "Open the packet" }).click();
  await expect(page).toHaveURL(
    /\/associations\/[0-9a-f-]{36}\/board-packets\/[0-9a-f-]{36}$/,
  );
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
  const cover = page.locator(".board-packet .packet-cover");
  await expect(cover.getByText(MONTH, { exact: true })).toBeVisible();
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
  const packetNote = page
    .getByRole("region", { name: "Manager's note", exact: true })
    .locator(".packet-note");
  expect(await packetNote.evaluate((element) => element.textContent)).toBe(
    CHANGED,
  );

  // The list of packets holds exactly one packet of January 2025.
  await page
    .getByRole("main")
    .getByRole("link", { name: "Board packets", exact: true })
    .click();
  const listed = page
    .getByRole("table", { name: "Board packets" })
    .locator("tbody tr");
  await expect(listed.first()).toBeVisible();
  const ofJanuary = listed.filter({
    has: page.getByRole("link", { name: MONTH, exact: true }),
  });
  await expect(ofJanuary).toHaveCount(1);
  await expect(ofJanuary.locator("td")).toHaveText([
    MONTH,
    "1",
    /^[A-Z][a-z]{2} \d{1,2}, \d{4}$/,
    labelOf(MANAGER_EMAIL),
    "With a note",
    // Nothing is recorded of the packet yet: each of the two cells says
    // so, with the words of the button it offers this manager
    // (docs/specs/r1-who-checked-and-what-was-sent.md).
    /^Not given\s*Record given$/,
    /^Not ratified\s*Record ratified$/,
  ]);

  // Read again from the server, the draft is still "Not used".
  await page
    .getByRole("main")
    .getByRole("link", { name: "Drafted reports", exact: true })
    .click();
  await expect(draftCard(page).locator(".report-head .pill")).toHaveText(
    "Not used",
  );
  await expect(page.locator("section.report-draft")).toHaveCount(1);
  expect(posted).toEqual(["make_board_packet", "reject_proposal"]);
});

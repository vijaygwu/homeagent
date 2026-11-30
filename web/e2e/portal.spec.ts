import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import {
  type Browser,
  expect,
  type Locator,
  type Page,
  test,
} from "@playwright/test";

// The synthetic company at full scale for seed 1, after
// scripts/check_month_close.sh has replayed the events of `assoc-001`
// through a day and closed its months. The test reads the files the replay
// read, which the `e2e` service sees at /repo, and works out from them the
// unit that owes the most and the unit with the largest credit, and what
// each owner must read. It gives those two owners a login, so it passes
// once for each database `make check` builds.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
const MANAGER_EMAIL = "manager1@example.com";
// The columns of the owners table that the test reads.
const EMAIL_COLUMN = 2;
const ACCESS_COLUMN = 3;
const LINK_START = "/portal/activate#token=";

type World = {
  associations: { key: string; name: string }[];
  units: { key: string; association: string; label: string; street: string }[];
  persons: { key: string; full_name: string; email: string }[];
  ownerships: { unit: string; persons: string[] }[];
};

type WorldEvent = {
  type: string;
  date: string;
  association: string;
  unit: string;
  amount_cents: number;
};

/** One owner the test follows: their home and what they must read. */
type Home = {
  unitKey: string;
  label: string;
  street: string;
  fullName: string;
  email: string;
  balanceCents: number;
  // The unit's charges and payments through `T`.
  documents: number;
};

function readWorld(): World {
  return JSON.parse(readFileSync(`${WORLD_DIR}/world.json`, "utf8"));
}

/** `T`: the latest day the association's events were replayed through. */
function replayedThrough(): string {
  const report: { association: string; through: string }[] = JSON.parse(
    readFileSync(`${WORLD_DIR}/replay-report.json`, "utf8"),
  );
  const days = report
    .filter((run) => run.association === ASSOCIATION_KEY)
    .map((run) => run.through)
    .sort();
  const latest = days[days.length - 1];
  expect(latest, "assoc-001 has a run in replay-report.json").toBeTruthy();
  return latest ?? "";
}

/**
 * The unit of the association that owes the most at `through` and the unit
 * with the largest credit, the lowest key winning a tie, each with the
 * first person of its ownership. A unit's balance is its assessments less
 * its payments dated on or before that day. Dates are written YYYY-MM-DD,
 * so they compare as text.
 */
function mostOwedAndMostCredit(world: World, through: string): [Home, Home] {
  const balances = new Map<string, number>();
  const documents = new Map<string, number>();
  for (const unit of world.units) {
    if (unit.association === ASSOCIATION_KEY) {
      balances.set(unit.key, 0);
      documents.set(unit.key, 0);
    }
  }
  const lines = readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8").split("\n");
  for (const line of lines) {
    // An event of the association has its key in the line.
    if (!line.includes(`"${ASSOCIATION_KEY}"`)) {
      continue;
    }
    const event: WorldEvent = JSON.parse(line);
    if (event.association !== ASSOCIATION_KEY || event.date > through) {
      continue;
    }
    const sign =
      event.type === "assessment_due"
        ? 1
        : event.type === "payment_received"
          ? -1
          : 0;
    if (sign !== 0) {
      balances.set(
        event.unit,
        (balances.get(event.unit) ?? 0) + sign * event.amount_cents,
      );
      documents.set(event.unit, (documents.get(event.unit) ?? 0) + 1);
    }
  }
  // By key, so that of two units with one figure the lowest key is first.
  const keys = [...balances.keys()].sort();
  let owed = keys[0] ?? "";
  let credit = keys[0] ?? "";
  for (const key of keys) {
    if ((balances.get(key) ?? 0) > (balances.get(owed) ?? 0)) {
      owed = key;
    }
    if ((balances.get(key) ?? 0) < (balances.get(credit) ?? 0)) {
      credit = key;
    }
  }
  const homeOf = (unitKey: string): Home => {
    const unit = world.units.find((entry) => entry.key === unitKey);
    const ownership = world.ownerships.find((entry) => entry.unit === unitKey);
    const person = world.persons.find(
      (entry) => entry.key === ownership?.persons[0],
    );
    expect(unit && person, `unit ${unitKey} has an owner`).toBeTruthy();
    return {
      unitKey,
      label: unit?.label ?? "",
      street: unit?.street ?? "",
      fullName: person?.full_name ?? "",
      email: person?.email ?? "",
      balanceCents: balances.get(unitKey) ?? 0,
      documents: documents.get(unitKey) ?? 0,
    };
  };
  return [homeOf(owed), homeOf(credit)];
}

/** Integer cents as "1,234.56", by string arithmetic of the test's own. */
function dollars(cents: number): string {
  const digits = String(Math.abs(cents)).padStart(3, "0");
  const whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${whole}.${digits.slice(-2)}`;
}

/** Sign in as the manager and open the association's owners page. */
async function openOwners(browser: Browser, name: string): Promise<Page> {
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(process.env.HA_STAFF_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
  const association = page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
  await expect(association).toHaveCount(1);
  // Into the association by its name, the row's link, and to its owners
  // by the tab.
  await association.getByRole("link", { name, exact: true }).click();
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Owners", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/owners$/);
  // By its exact name: the header above the tabs holds a heading of the
  // association's name, and "Taylor Homeowners Association" holds the word.
  await expect(
    page.getByRole("heading", { name: "Owners", exact: true }),
  ).toBeVisible();
  return page;
}

/** The sign-in address of the manager's company, as the owners page shows
 * it under its heading: this site, and /portal/signin/<company id>. */
async function signInAddressOn(manager: Page): Promise<string> {
  const line = manager.locator(".owners-address");
  await expect(line).toHaveText(/^Owners sign in at \S+$/);
  const address = (await line.locator("span").textContent()) ?? "";
  const origin = new URL(manager.url()).origin;
  expect(address).toMatch(/\/portal\/signin\/[0-9a-f-]{36}$/);
  expect(address.startsWith(`${origin}/portal/signin/`)).toBe(true);
  return address;
}

/** The row of a unit and its owner, pressing "Load more" until it is
 * shown. */
async function ownerRow(page: Page, home: Home): Promise<Locator> {
  const rows = page.locator("tbody tr");
  const row = rows
    .filter({ has: page.getByRole("cell", { name: home.label, exact: true }) })
    .filter({
      has: page.getByRole("cell", { name: home.fullName, exact: true }),
    });
  await expect(rows.first()).toBeVisible();
  while ((await row.count()) === 0) {
    const shown = await rows.count();
    // With no further page the owner is not in the list, and this fails.
    await page.getByRole("button", { name: "Load more" }).click();
    await expect(rows).not.toHaveCount(shown);
  }
  await expect(row).toHaveCount(1);
  return row;
}

/** What the owner's page must say of the home, whatever today's date is. */
function sentenceOf(home: Home): RegExp {
  const amount = dollars(home.balanceCents).replace(/[.,]/g, "\\$&");
  const start = home.balanceCents > 0 ? "You owe" : "You have a credit of";
  return new RegExp(`^${start} \\$${amount} as of \\d{4}-\\d{2}-\\d{2}\\.$`);
}

/** The owner's page shows the home, the figure, and one activity row for
 * each of the unit's charges and payments. */
async function expectHome(page: Page, home: Home) {
  await expect(page).toHaveURL(/\/portal$/);
  const section = page.locator("section").filter({
    has: page.getByRole("heading", {
      name: `${home.label}, ${home.street}`,
      exact: true,
    }),
  });
  await expect(section).toHaveCount(1);
  await expect(section.locator(".portal-balance")).toHaveText(sentenceOf(home));
  const loadMore = section.getByRole("button", { name: "Load more" });
  await expect(section.locator("tbody tr").first()).toBeVisible();
  while ((await loadMore.count()) > 0) {
    const shown = await section.locator("tbody tr").count();
    await loadMore.click();
    await expect(section.locator("tbody tr")).not.toHaveCount(shown);
  }
  // Every ownership of the world began with its books, so nothing is
  // brought forward: the rows are the unit's documents and no more.
  await expect(section.locator("tbody tr")).toHaveCount(home.documents);
  await expect(section.getByText("Balance brought forward")).toHaveCount(0);
}

/**
 * One owner, from the invite to the balance: the manager invites them and
 * reads the link; in a browser of their own the owner opens it, sets a
 * password, reads their home, signs out and signs in again.
 */
async function inviteAndRead(
  browser: Browser,
  manager: Page,
  home: Home,
  signInAddress: string,
) {
  const row = await ownerRow(manager, home);
  await expect(row.locator("td").nth(EMAIL_COLUMN)).toHaveText(home.email);
  await expect(row.locator("td").nth(ACCESS_COLUMN)).toHaveText("No login");
  await row.getByRole("button", { name: "Invite", exact: true }).click();
  const field = row.getByLabel("Sign-up link");
  await expect(field).toBeVisible();
  const link = await field.inputValue();
  // Compared without being shown: a link must never be in a test's output.
  const origin = new URL(manager.url()).origin;
  expect(
    link.startsWith(`${origin}${LINK_START}`) &&
      link.length > origin.length + LINK_START.length + 40,
    "the field holds a sign-up link of this site",
  ).toBe(true);
  await expect(row.getByRole("alert")).toHaveCount(0);
  await expect(row.locator("td").nth(ACCESS_COLUMN)).toHaveText(
    /^Invited, link expires [A-Z][a-z]{2} \d{1,2}, \d{4}$/,
  );
  await expect(
    row.getByText(
      /^Give this link to the owner\. It works once and expires on /,
    ),
  ).toBeVisible();

  // The owner, in a browser with no cookies. The password is made up here
  // and never shown.
  const password = `e2e-${randomUUID()}`;
  const context = await browser.newContext();
  const page = await context.newPage();
  // Opened so that a failure says only that it failed: the error of a
  // navigation names its address, and the address is the link.
  const opened = await page.goto(link).then(
    () => true,
    () => false,
  );
  expect(opened, "the sign-up link opens").toBe(true);
  await expect(
    page.getByRole("heading", { name: `Set a password for ${home.email}` }),
  ).toBeVisible();
  // The token is no longer in the address. Compared without being shown:
  // if it were still there, the address would be the link.
  await expect
    .poll(() => page.url() === `${origin}/portal/activate`, {
      message: "the address is /portal/activate, with no token after it",
    })
    .toBe(true);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByLabel("Repeat password").fill(password);
  await page.getByRole("button", { name: "Set password" }).click();
  await expectHome(page, home);
  await expect(page.getByText(home.fullName, { exact: true })).toBeVisible();
  // The owner's page names the address to come back to: their company's.
  await expect(page.locator(".portal-address")).toHaveText(
    `To sign in again, use this address: ${signInAddress}`,
  );

  // Signed out, the page shown is the sign-in page of that company, and
  // /portal leads to it too.
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(signInAddress);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.goto("/portal");
  await expect(page).toHaveURL(signInAddress);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();

  // Signed in again with the email and the password: the same figure.
  await page.getByLabel("Email").fill(home.email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expectHome(page, home);

  // An owner's session opens nothing of the staff app: its pages lead to
  // the staff sign-in page.
  await page.goto("/associations");
  await expect(page).toHaveURL(/\/signin$/);
  expect(new URL(page.url()).pathname).toBe("/signin");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await context.close();
}

// protects=a manager can invite an owner and the owner can set a password, sign in and read the right balance, in a real browser;
// fails_when=any step of P1-24 fails;
// no_claim=Chromium only; two owners; one association.
test("a manager invites two owners, who set a password and read their balance", async ({
  browser,
}) => {
  expect(process.env.HA_STAFF_PASSWORD, "HA_STAFF_PASSWORD").toBeTruthy();
  const world = readWorld();
  const name =
    world.associations.find((entry) => entry.key === ASSOCIATION_KEY)?.name ??
    "";
  expect(name).toBeTruthy();
  const through = replayedThrough();
  const [owes, inCredit] = mostOwedAndMostCredit(world, through);
  // The world has both: a unit that owes and a unit in credit, two homes
  // of two people.
  expect(owes.balanceCents).toBeGreaterThan(0);
  expect(inCredit.balanceCents).toBeLessThan(0);
  expect(owes.unitKey).not.toBe(inCredit.unitKey);
  expect(owes.email).not.toBe(inCredit.email);
  expect(owes.documents).toBeGreaterThan(0);
  expect(inCredit.documents).toBeGreaterThan(0);

  const manager = await openOwners(browser, name);
  const signInAddress = await signInAddressOn(manager);
  await inviteAndRead(browser, manager, owes, signInAddress);
  await inviteAndRead(browser, manager, inCredit, signInAddress);

  // Back as the manager, with the list fetched anew: both have a login.
  await manager.reload();
  await expect(
    manager.getByRole("heading", { name: "Owners", exact: true }),
  ).toBeVisible();
  for (const home of [owes, inCredit]) {
    const row = await ownerRow(manager, home);
    await expect(row.locator("td").nth(ACCESS_COLUMN)).toHaveText("Active");
    await expect(
      row.getByRole("button", { name: "Reset link", exact: true }),
    ).toBeVisible();
  }
  await manager.context().close();
});

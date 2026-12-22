import { randomUUID } from "node:crypto";
import { mkdirSync, readFileSync, rmSync, statSync } from "node:fs";
import { type Browser, expect, type Page, test } from "@playwright/test";

// A question an owner asks in the portal, answered by a person
// (docs/specs/m4-3-homeowner-assistant.md, "The gate"), against the real
// server.
//
// It runs alone, by `playwright.owner-questions.config.ts`, after every
// other browser file but the vendors' invoices' and the inbox's, which open
// no question. It invites
// an owner of `assoc-002`, whom no other browser file signs in, has them
// ask one question, has the manager the world assigns that association
// reply, and has the owner read the reply. A question and a reply are never
// changed or deleted, and an owner is invited once, so this file passes
// once for each database `make check` builds. It leaves no question that
// waits.
//
// People, homes, the association and the staff are the world's files'; no
// name of the world is written here. The question and the reply are
// made-up sentences, written for this file.
const WORLD_FILE = "/repo/var/world/seed-1-full/world.json";
const ASSOCIATION_KEY = "assoc-002";
const WIDE = { width: 1440, height: 960 };
const NARROW = { width: 390, height: 844 };

const LOOK_DIR = "/repo/var/look";
const THE_OWNERS_PAGE = "120-owner-asked-question";
const THE_STAFFS_PAGE = "121-owner-question-staff";
const NAMES = [THE_STAFFS_PAGE, THE_OWNERS_PAGE];
const taken: string[] = [];

const QUESTION = "May I plant a small tree beside my front door?";
const REPLY =
  "Yes, a small tree is fine.\nPlease keep it a step away from the path.";

test.use({ viewport: WIDE, timezoneId: "America/Los_Angeles" });

type World = {
  company: { name: string };
  associations: { key: string; name: string }[];
  units: { key: string; association: string; label: string; street: string }[];
  persons: { key: string; full_name: string; email: string }[];
  ownerships: { unit: string; persons: string[] }[];
  staff: { key: string; email: string; role: string }[];
  staff_assignments: { association: string; staff: string }[];
};

/** Who asks, about what, and who answers: the home of the association with
 * the lowest key whose first owner owns that home and no other. */
function cast() {
  const world: World = JSON.parse(readFileSync(WORLD_FILE, "utf8"));
  const association = world.associations.find(
    ({ key }) => key === ASSOCIATION_KEY,
  );
  const assigned = world.staff_assignments.find(
    (one) => one.association === ASSOCIATION_KEY,
  );
  const manager = world.staff.find(({ key }) => key === assigned?.staff);
  const homes = world.units
    .filter((unit) => unit.association === ASSOCIATION_KEY)
    .sort((left, right) => (left.key < right.key ? -1 : 1));
  for (const home of homes) {
    const [first] =
      world.ownerships.find(({ unit }) => unit === home.key)?.persons ?? [];
    const owned = world.ownerships.filter(({ persons }) =>
      persons.includes(first ?? ""),
    );
    const person = world.persons.find(({ key }) => key === first);
    if (association && manager && person?.email && owned.length === 1) {
      return {
        company: world.company.name,
        association: association.name,
        manager: manager.email,
        home,
        person,
      };
    }
  }
  throw new Error(`no owner of one home in ${ASSOCIATION_KEY}`);
}

/** A page of its own, signed in as a staff member. */
async function signedInStaff(browser: Browser, email: string): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await page.goto("/signin");
  await page.getByLabel("Email").fill(email);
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

/** The row of a home and its owner on the association's owners page,
 * pressing "Load more" until it is there. */
async function ownerRow(page: Page, label: string, name: string) {
  const rows = page.locator("tbody tr");
  const row = rows
    .filter({ has: page.getByRole("cell", { name: label, exact: true }) })
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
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

/** Opens the link and sets a made-up password. It answers how far it came
 * and asserts nothing: a failure's message, and the picture Playwright
 * takes of it, would hold the link or the password. */
async function setsPassword(page: Page, link: string): Promise<string> {
  let step = "open the link";
  try {
    await page.goto(link);
    const password = `e2e-${randomUUID()}`;
    step = "type the password";
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByLabel("Repeat password").fill(password);
    step = "set the password";
    await page.getByRole("button", { name: "Set password" }).click();
    step = "arrive at the owner's homes";
    await page.waitForURL(/\/portal$/);
    return "done";
  } catch {
    await page.close();
    return step;
  }
}

test("an owner asks a question in the portal, a manager replies, and the owner reads the reply", async ({
  browser,
}) => {
  const { company, association, manager, home, person } = cast();
  const staff = await signedInStaff(browser, manager);

  // The manager invites the owner from the association's owners page.
  await staff
    .getByRole("link", { name: association, exact: true })
    .first()
    .click();
  await staff
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Owners", exact: true })
    .click();
  const row = await ownerRow(staff, home.label, person.full_name);
  await row.getByRole("button", { name: "Invite", exact: true }).click();
  const field = row.getByLabel("Sign-up link");
  await expect(field).toBeVisible();
  const link = await field.inputValue();
  // The page that shows the link is left before anything else can fail.
  await staff.goto("/owner-questions");

  const owner = await (await browser.newContext()).newPage();
  const came = await setsPassword(owner, link);
  expect(came, "the owner opens the link and sets a password").toBe("done");

  // Nothing waits before the owner asks.
  await expect(staff.getByText("No question waits.")).toBeVisible();

  // The owner goes from their homes to the page and asks.
  await owner.getByRole("link", { name: "Ask a question" }).click();
  await expect(owner).toHaveURL(/\/portal\/ask$/);
  await expect(
    owner.getByText("You have not asked a question yet."),
  ).toBeVisible();
  await expect(
    owner.getByText(`Your question is about ${home.label}, ${home.street}.`),
  ).toBeVisible();
  await owner.getByRole("textbox", { name: "Your question" }).fill(QUESTION);
  await owner.getByRole("button", { name: "Send question" }).click();
  await expect(
    owner.getByText(`Your question was sent to the staff of ${company}.`),
  ).toBeVisible();
  const asked = owner.locator(".ask-list > li");
  await expect(asked).toHaveCount(1);
  await expect(asked).toContainText(QUESTION);
  await expect(asked).toContainText(
    `Sent to the staff of ${company}. Their reply will be shown here.`,
  );

  // The manager finds it on Work, which names it by its home and holds
  // none of its text, and follows it to its own address.
  await staff.goto("/work");
  const waits = staff.locator('main a[href^="/owner-questions/"]');
  await expect(waits).toHaveCount(1);
  await expect(waits).toContainText(home.label);
  await expect(staff.getByRole("main")).not.toContainText(QUESTION);
  await waits.click();
  await expect(staff).toHaveURL(/\/owner-questions\/[0-9a-f-]{36}$/);
  const pane = staff.locator(".owner-question-pane");
  await expect(
    pane.getByRole("heading", { name: `Question from ${person.full_name}` }),
  ).toBeVisible();
  await expect(pane.locator(".owner-question-text")).toHaveText(QUESTION);
  await expect(pane.getByText("Nobody has replied yet.")).toBeVisible();
  await expectFits(staff, "the staff's page with a question that waits");
  await photograph(staff, THE_STAFFS_PAGE);
  await staff.setViewportSize(NARROW);
  await expectFits(staff, "the staff's page at 390 by 844");
  await staff.setViewportSize(WIDE);

  await pane.getByRole("textbox", { name: "Your reply" }).fill(REPLY);
  await pane.getByRole("button", { name: "Reply", exact: true }).click();
  await expect(pane.locator(".owner-question-reply")).toHaveText(REPLY);
  await expect(pane.getByRole("textbox")).toHaveCount(0);
  await expect(staff.getByText("No question waits.")).toBeVisible();

  // The owner reads the reply where they asked.
  await owner.reload();
  await expect(asked).toHaveCount(1);
  await expect(asked).toContainText(`Reply from the staff of ${company}, `);
  await expect(asked.locator(".ask-reply .ask-words")).toHaveText(REPLY);
  await expectFits(owner, "the owner's page with a reply");
  await photograph(owner, THE_OWNERS_PAGE);
  await owner.setViewportSize(NARROW);
  await expectFits(owner, "the owner's page at 390 by 844");
  await expect(
    owner.getByRole("button", { name: "Send question" }),
  ).toBeVisible();
});

// The photographs a run wrote are the two named above.
test("the run took the two photographs it names", () => {
  expect(taken).toEqual(NAMES);
});

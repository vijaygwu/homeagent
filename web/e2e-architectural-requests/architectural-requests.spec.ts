import { randomUUID } from "node:crypto";
import { mkdirSync, readFileSync, rmSync, statSync } from "node:fs";
import {
  type Browser,
  expect,
  type Locator,
  type Page,
  test,
} from "@playwright/test";

// An owner's request to change the outside of a home, from the owner's
// press to a corrected decision (docs/specs/m2-3-architectural-requests.md,
// "The gate"), against the real server.
//
// It runs alone, by `playwright.architectural-requests.config.ts`, after
// every other browser file but the inbox's, which opens no request. It
// works in `assoc-004`, which no other browser file and no script of
// `make check` names, and in whose documents silence counts as approval. A
// request and a decision are never changed or deleted and an owner has one
// login, so this file passes once for each database `make check` builds.
//
// It leaves one more owner with a login and two decided requests. Neither
// waits, so the counts beside the side links are after it what they were.
//
// The association, the home, the owner and the manager are the world's
// files'; no name of the world is written here. What was asked and what was
// decided are made up for this file.
const WORLD_FILE = "/repo/var/world/seed-1-full/world.json";
const ASSOCIATION_KEY = "assoc-004";
const WIDE = { width: 1440, height: 960 };
const NARROW = { width: 390, height: 844 };

const LOOK_DIR = "/repo/var/look";
const THE_STAFFS_FORM = "126-architectural-request-staff-form";
const THE_OWNERS_PAGE = "127-owner-change-approved-with-conditions";
const NAMES = [THE_STAFFS_FORM, THE_OWNERS_PAGE];
const taken: string[] = [];

const KIND = "Fence or gate";
const FIRST_TEXT = "A cedar fence, six feet high, along the back of the lot.";
const NEEDED =
  "Please say which stain, and how far the fence is from the lot line.";
const SECOND_TEXT = `${FIRST_TEXT}\nNatural stain, one foot inside the lot line.`;
const CONDITIONS =
  "The fence is no higher than six feet.\nThe finished side faces the street.";
// The section of the declaration that asks for the committee's approval.
const SECTION = /, section 7\.1, /;

// The page's day and the server's are one here: a day before the request
// was sent is refused by the server's day, which is UTC's, and the mark
// "Overdue" is of the page's.
test.use({ viewport: WIDE, timezoneId: "UTC" });

/** A day so many days from today, as a field of a day takes it. */
function dayFromToday(days: number): string {
  return new Date(Date.now() + days * 86_400_000).toISOString().slice(0, 10);
}

type World = {
  company: { name: string };
  associations: { key: string; name: string }[];
  units: { key: string; association: string; label: string; street: string }[];
  persons: { key: string; full_name: string; email: string }[];
  ownerships: { unit: string; persons: string[] }[];
  staff: { key: string; email: string; role: string }[];
  staff_assignments: { association: string; staff: string }[];
};

/** Who asks, about what, and who records the decision: the home of the association with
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

/** The page as it stands fits both windows, and is left at the wide one. */
async function expectFitsBoth(page: Page, where: string): Promise<void> {
  await expectFits(page, `${where} at 1440 by 960`);
  await page.setViewportSize(NARROW);
  await expectFits(page, `${where} at 390 by 844`);
  await page.setViewportSize(WIDE);
}

/** Records what the form asks for: shows what the owner will read, answers
 * it, and presses "Record it". */
async function recordsIt(pane: Locator): Promise<string> {
  await pane.getByRole("button", { name: "Continue", exact: true }).click();
  const words = pane.locator(".architectural-preview .change-decision");
  await expect(words).toBeVisible();
  const read = (await words.textContent()) ?? "";
  await pane.getByRole("button", { name: "Record it", exact: true }).click();
  await expect(pane.locator(".architectural-confirm")).toHaveCount(0);
  return read;
}

// protects=the gate of docs/specs/m2-3-architectural-requests.md, in a real browser: an owner a manager invited asks to change the outside of their home; the manager finds no day to decide by, records one that has passed and reads "Overdue" on the request, the list and Work, and a later one, and the mark goes; asks for more information, after which the owner sends the request again; records an approval, corrects it to one with conditions that rests on section 7.1 of the declaration, and the owner reads word for word what the manager was shown, with the line that it is a correction;
// fails_when=the owner's home no longer leads to the page; a request is missing from the list, from Work or from the count beside the side link, or is still there once it is decided; a day that has passed is not marked in one of the three places, or a later one is; the documents' search finds no section 7.1; the owner is offered no "Send it again" or the earlier request keeps it once it was sent; what the owner reads is not what "Continue" showed, or holds the earlier record or the day to decide by; Work shows the owner's words; a press sends another command than its own one; or a page is wider than its window at 1440 by 960 or at 390 by 844;
// no_claim=Chromium only, in the zone of UTC; one home, one kind and three of the six outcomes. Every refusal, a denial, a closing, a request put back and two people at once are the pages' and the server's own tests.
test("an owner asks to change their home, sends it again when asked for more, and reads a corrected approval with its conditions", async ({
  browser,
}) => {
  expect(process.env.HA_STAFF_PASSWORD, "HA_STAFF_PASSWORD").toBeTruthy();
  const { company, association, manager, home, person } = cast();
  const staff = await signedInStaff(browser, manager);
  const posted: string[] = [];
  staff.on("request", (request) => {
    const command = /\/api\/commands\/([a-z_]+)$/.exec(request.url());
    if (request.method() === "POST" && command) {
      posted.push(command[1] ?? "");
    }
  });
  const place = staff
    .getByRole("navigation", { name: "Main", exact: true })
    .getByRole("link", { name: "Architectural requests" });
  const beside = place.locator(".place-count");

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
  await staff.goto("/architectural-requests");
  await expect(
    staff.getByText("No request waits for a decision."),
  ).toBeVisible();
  await expect(beside).toHaveCount(0);

  const owner = await (await browser.newContext()).newPage();
  const came = await setsPassword(owner, link);
  expect(came, "the owner opens the link and sets a password").toBe("done");

  // The owner goes from their home to the page and asks.
  await owner
    .getByRole("link", { name: /^Ask to change the outside of your home/ })
    .click();
  await expect(owner).toHaveURL(/\/portal\/changes$/);
  await expect(
    owner.getByText("You have not sent a request yet."),
  ).toBeVisible();
  const kind = owner.getByRole("combobox", {
    name: "What do you want to change?",
  });
  const box = owner.getByRole("textbox", { name: "Describe the change" });
  const send = owner.getByRole("button", { name: "Send request" });
  const sent = owner.getByText(
    `Your request was sent to the staff of ${company}.`,
  );
  const asked = owner.locator(".changes-request");
  await kind.selectOption({ label: KIND });
  await box.fill(FIRST_TEXT);
  await send.click();
  await expect(sent).toBeVisible();
  await expect(asked).toHaveCount(1);
  await expect(asked).toContainText("With the staff");
  await expect(box).toHaveValue("");

  // The manager opens it from the list. No day to decide by is recorded,
  // and the documents are searched for the limit.
  await staff.reload();
  const rows = staff.locator(".architectural-table tbody tr");
  await expect(rows).toHaveCount(1);
  await expect(beside).toHaveText(/^1(?![0-9])/);
  await expect(rows).toContainText(person.full_name);
  await expect(rows).toContainText("No day to decide by");
  await rows.getByRole("link").click();
  await expect(staff).toHaveURL(/\/architectural-requests\/[0-9a-f-]{36}/);
  const pane = staff.locator(".architectural-pane");
  await expect(pane.locator(".architectural-text")).toHaveText(FIRST_TEXT);
  await expect(
    pane.getByText("No day to decide by is recorded."),
  ).toBeVisible();
  await pane.getByRole("link", { name: "Find the time limit" }).click();
  await expect(
    pane.getByRole("heading", { name: "What the documents say" }),
  ).toBeFocused();
  await expect(
    pane.locator(".architectural-hits").getByRole("link", { name: SECTION }),
  ).toBeVisible();
  await expectFitsBoth(staff, "the staff's page with a request that waits");

  // A day that has passed is marked on the request, on the list and on
  // Work; a later one is not.
  const dayField = pane.getByLabel("Day to decide by");
  const stands = pane.locator(".architectural-day-stands");
  const inPane = pane
    .locator(".architectural-day")
    .getByText("Overdue", { exact: true });
  const inList = rows.getByText("Overdue", { exact: true });
  const onWork = staff
    .getByRole("main")
    .locator("li, tr")
    .filter({ has: staff.locator('a[href^="/architectural-requests/"]') })
    .last();
  const address = new URL(staff.url()).pathname;
  await dayField.fill(dayFromToday(-1));
  await pane.getByRole("button", { name: "Record the day" }).click();
  await expect(stands).toBeVisible();
  await expect(inPane).toBeVisible();
  await expect(inList).toBeVisible();
  await staff.goto("/work");
  await expect(onWork).toContainText(home.label);
  await expect(onWork).toContainText("Decide by");
  await expect(onWork).toContainText("Overdue");
  await expect(staff.getByRole("main")).not.toContainText(FIRST_TEXT);

  await staff.goto(address);
  await pane.getByRole("button", { name: "Change the day" }).click();
  await dayField.fill(dayFromToday(30));
  await pane.getByRole("button", { name: "Record the day" }).click();
  await expect(inPane).toHaveCount(0);
  await expect(inList).toHaveCount(0);
  await expect(rows).toContainText("Decide by");
  await staff.goto("/work");
  await expect(onWork).toContainText("Decide by");
  await expect(onWork).not.toContainText("Overdue");

  // The manager asks for more, and the owner sends it again.
  await staff.goto(address);
  const record = pane.getByRole("button", { name: "Record what was decided" });
  const what = pane.getByRole("combobox", { name: "What was decided?" });
  await record.click();
  await what.selectOption({ label: "Ask for more information" });
  await pane.getByRole("textbox", { name: "What is needed" }).fill(NEEDED);
  await recordsIt(pane);
  await expect(pane.locator(".architectural-head")).toContainText(
    "More information asked for",
  );
  await expect(beside).toHaveCount(0);

  await owner.reload();
  await expect(asked).toContainText("More information needed");
  await expect(asked).toContainText(NEEDED);
  await owner.getByRole("button", { name: "Send it again" }).click();
  await expect(box).toHaveValue(FIRST_TEXT);
  await expect(kind.locator("option:checked")).toHaveText(KIND);
  await box.fill(SECOND_TEXT);
  await send.click();
  await expect(asked).toHaveCount(2);
  // Newest first: the earlier one says that it was sent again.
  await expect(asked.nth(1)).toContainText("You sent this again on");
  await expect(
    owner.getByRole("button", { name: "Send it again" }),
  ).toHaveCount(0);

  // The later one, which leads back to the first.
  await staff.goto("/architectural-requests");
  await expect(rows).toHaveCount(1);
  await rows.getByRole("link").click();
  await expect(pane.locator(".architectural-text")).toHaveText(SECOND_TEXT);
  await expect(
    pane.getByText("for which more information was asked"),
  ).toBeVisible();

  // An approval by the committee, today, on section 7.1.
  const choosesSection = async () => {
    const found = pane
      .locator(".architectural-hits > li")
      .filter({ has: staff.getByRole("link", { name: SECTION }) });
    await found.getByRole("button", { name: "Choose this section" }).click();
    await expect(pane.locator(".architectural-section")).toContainText(
      "section 7.1",
    );
  };
  const decides = async (outcome: string) => {
    await what.selectOption({ label: outcome });
    await pane
      .getByRole("combobox", { name: "Decided by" })
      .selectOption({ label: "The architectural committee" });
    await pane.getByLabel("Decided on").fill(dayFromToday(0));
    await choosesSection();
  };
  await record.click();
  await decides("Approved");
  await recordsIt(pane);
  await expect(pane.locator(".architectural-records li")).toHaveCount(1);
  await expect(beside).toHaveCount(0);

  // Corrected to one with conditions: both records stay.
  await pane.getByRole("button", { name: "Correct this" }).click();
  await decides("Approved with conditions");
  await pane.getByRole("textbox", { name: "Conditions" }).fill(CONDITIONS);
  await photograph(staff, THE_STAFFS_FORM);
  await expectFitsBoth(staff, "the staff's page with the form open");
  const read = await recordsIt(pane);
  expect(read).toContain("This corrects what was shown here on");
  await expect(pane.locator(".architectural-records > ol > li")).toHaveCount(2);
  await expect(pane.locator(".architectural-earlier")).toContainText(
    "Earlier record",
  );

  // The owner reads what the manager was shown, word for word, and neither
  // the earlier record nor the day to decide by.
  await owner.reload();
  const newest = asked.first();
  await expect(newest).toContainText("Approved with conditions");
  await expect(newest.locator(".change-decision")).toHaveCount(1);
  expect(await newest.locator(".change-decision").textContent()).toBe(read);
  await expect(owner.getByRole("main")).not.toContainText("Decide by");
  await expect(owner.getByRole("main")).not.toContainText(manager);
  await photograph(owner, THE_OWNERS_PAGE);
  await expectFitsBoth(owner, "the owner's page with the conditions");

  // The owner's home shows the later one alone: it stands for the first.
  await owner.goto("/portal");
  await expect(owner.locator(".home-recent li")).toHaveCount(1);
  await expect(owner.locator(".home-recent li")).toContainText(
    "Approved with conditions",
  );
  await expectFitsBoth(owner, "the owner's home");

  // Nothing waits, and each press sent its own command.
  await staff.goto("/architectural-requests");
  await expect(
    staff.getByText("No request waits for a decision."),
  ).toBeVisible();
  expect(posted).toEqual([
    "invite_owner",
    "record_architectural_decide_by_day",
    "record_architectural_decide_by_day",
    "decide_architectural_request",
    "decide_architectural_request",
    "decide_architectural_request",
  ]);
});

// protects=a run of this file wrote its two photographs and no other;
// fails_when=one was not taken or was taken twice;
// no_claim=what a photograph shows is judged by eye.
test("the run took its two photographs", () => {
  expect(taken).toEqual(NAMES);
});

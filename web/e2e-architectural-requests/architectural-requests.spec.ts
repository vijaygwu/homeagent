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
// "The gate"), against the real server; and before it the two requests the
// demo's seed left, each with what the architectural request agent found in
// its association's documents (docs/specs/m4-8-architectural-request-agent.md,
// "The demo and the gate").
//
// It runs alone, by `playwright.architectural-requests.config.ts`, after
// every other browser file but the inbox's, which opens no request, and
// directly after `scripts/check_architectural_requests.sh`, which leaves two
// requests that wait: a roof of `assoc-003` and a pergola of `assoc-001`.
// Both are decided first, so that the rest starts from a page on which
// nothing waits. The rest works in `assoc-004`, which no other browser file
// and no script of `make check` names, and in whose documents silence counts
// as approval. A request and a decision are never changed or deleted and an
// owner has one login, so this file passes once for each database `make
// check` builds.
//
// Every request it sends is read by the stand-in as it is stored, so each
// has a card and a proposed day.
//
// It leaves one more owner with a login and four decided requests. None
// waits, and no proposed day does, so the counts beside the side links are
// after it what they were before the seed.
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
const THE_CARD = "128-architectural-request-found-in-documents";
const ASKED_FOR = "129-architectural-request-ask-for-these";
// In the order they are taken.
const NAMES = [THE_CARD, ASKED_FOR, THE_STAFFS_FORM, THE_OWNERS_PAGE];
const taken: string[] = [];

const KIND = "Fence or gate";
const FIRST_TEXT = "A cedar fence, six feet high, along the back of the lot.";
const NEEDED =
  "Please say which stain, and how far the fence is from the lot line.";
const SECOND_TEXT = `${FIRST_TEXT}\nNatural stain, one foot inside the lot line.`;
const CONDITIONS =
  "The fence is no higher than six feet.\nThe finished side faces the street.";
// The two texts `seed_architectural_requests` sends.
const SEEDED_ROOF = "Replace the roof with standing seam metal in dark bronze.";
const SEEDED_PERGOLA = "Add a pergola over the back patio.";
const DENIED_FOR =
  "The roofs of the association are of one kind, and this is another.";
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

/** What the staff's page of the requests is worked by. */
function theStaffsPage(staff: Page) {
  const pane = staff.locator(".architectural-pane");
  const record = pane.getByRole("button", { name: "Record what was decided" });
  const what = pane.getByRole("combobox", { name: "What was decided?" });
  return {
    rows: staff.locator(".architectural-table tbody tr"),
    beside: staff
      .getByRole("navigation", { name: "Main", exact: true })
      .getByRole("link", { name: "Architectural requests" })
      .locator(".place-count"),
    // The lines of Work that lead to a request: its own, and one for each
    // proposed day that waits.
    onWork: staff
      .getByRole("main")
      .locator("tr")
      .filter({ has: staff.locator('a[href^="/architectural-requests/"]') }),
    pane,
    record,
    what,
    another: pane.getByRole("button", { name: "Record another day" }),
    /** Fills in a decision by the committee, today, on section 7.1. */
    decides: async (outcome: string) => {
      await what.selectOption({ label: outcome });
      await pane
        .getByRole("combobox", { name: "Decided by" })
        .selectOption({ label: "The architectural committee" });
      await pane.getByLabel("Decided on").fill(dayFromToday(0));
      const found = pane
        .locator(".architectural-hits > li")
        .filter({ has: staff.getByRole("link", { name: SECTION }) });
      await found.getByRole("button", { name: "Choose this section" }).click();
      await expect(pane.locator(".architectural-section")).toContainText(
        "section 7.1",
      );
    },
  };
}

/** Opens Work, and waits until it has read what waits. */
async function showsWork(staff: Page, address = "/work"): Promise<void> {
  const main = staff.getByRole("main");
  await staff.goto(address);
  await expect(
    main.getByRole("heading", { name: "Work", exact: true }),
  ).toBeVisible();
  await expect(main.getByText("Loading the work…")).toHaveCount(0);
  await expect(main.getByRole("alert")).toHaveCount(0);
}

/** The two requests the seed left, each decided from what its card says. */
async function decidesTheSeeded(staff: Page, company: string): Promise<void> {
  const { rows, beside, onWork, pane, record, what, decides } =
    theStaffsPage(staff);
  const card = pane.locator(".architectural-found");
  const parts = card.locator(".architectural-finding");
  const quotes = card.locator("blockquote.architectural-quote");
  /** The Work of the open request's association, by the card's own link to
   * its documents. */
  const workOfIt = async () => {
    const href = await quotes
      .first()
      .locator("xpath=following::a[1]")
      .getAttribute("href");
    const id = /^\/associations\/([0-9a-f-]{36})\//.exec(href ?? "")?.[1];
    expect(id, "the association's id in the link").toBeTruthy();
    return `/work?association_id=${id}`;
  };
  await staff.goto("/architectural-requests");
  await expect(rows).toHaveCount(2);
  await expect(beside).toHaveText(/^2(?![0-9])/);
  const roof = rows.filter({ hasText: SEEDED_ROOF });
  await expect(roof).toContainText("No day to decide by");
  await expect(roof).toContainText("Silence approves");
  await expect(rows.filter({ hasText: SEEDED_PERGOLA })).not.toContainText(
    "Silence approves",
  );

  // The roof. The card has its four parts, each with the sentence it rests
  // on, and no day is recorded.
  await roof.getByRole("link").click();
  await expect(pane.locator(".architectural-text")).toHaveText(SEEDED_ROOF);
  await expect(
    card.getByRole("heading", { name: "Found in the documents" }),
  ).toBeVisible();
  await expect(card).toContainText("It does not say whether to approve.");
  await expect(parts).toHaveCount(4);
  await expect(quotes).toHaveCount(4);
  const quoted = await quotes.allTextContents();
  await expect(parts.nth(0)).toContainText(
    "The association has 60 days to decide.",
  );
  await expect(parts.nth(1)).toContainText(
    "If nobody answers in time, the request counts as approved.",
  );
  await expect(parts.nth(2)).toContainText(
    "The rules ask for drawings and samples. Check whether the company has them.",
  );
  await expect(parts.nth(3)).toContainText(
    "The association looks after this part of the home.",
  );
  await expect(card.getByRole("button", { name: "Ask for these" })).toHaveCount(
    0,
  );
  await expect(
    pane.getByText("No day to decide by is recorded."),
  ).toBeVisible();
  const itsWork = await workOfIt();
  const address = new URL(staff.url()).pathname;
  await showsWork(staff, itsWork);
  // A decision to record, and a day to record.
  await expect(onWork).toHaveCount(2);
  await staff.goto(address);
  await expect(parts).toHaveCount(4);
  await photograph(staff, THE_CARD);
  await expectFitsBoth(staff, "the staff's page with what was found");

  // The day the sentence gives is the day that is recorded.
  const says = (await parts.nth(0).textContent()) ?? "";
  const [, day = "", from = ""] =
    /Decide by (.+?)\. That is 60 days from (.+?), the earliest day/.exec(
      says,
    ) ?? [];
  expect(
    (Date.parse(`${day} UTC`) - Date.parse(`${from} UTC`)) / 86_400_000,
    "the days between the two days of the card",
  ).toBe(60);
  await card.getByRole("button", { name: "Record this day" }).click();
  await expect(pane.locator(".architectural-day-stands")).toHaveText(day);
  await expect(card.getByRole("button")).toHaveCount(0);
  await expect(roof).toContainText(`Decide by ${day}`);
  await expect(beside).toHaveText(/^2(?![0-9])/);

  await record.click();
  await decides("Denied");
  await pane.getByRole("textbox", { name: "Reason" }).fill(DENIED_FOR);
  expect(await recordsIt(pane)).toContain(DENIED_FOR);
  await expect(pane.locator(".architectural-head")).toContainText("Denied");
  await expect(beside).toHaveText(/^1(?![0-9])/);

  // The pergola, which names no color and no material. The text is filled
  // in, a person changes one word of it, and what they left is recorded.
  await staff.goto("/architectural-requests");
  await expect(rows).toHaveCount(1);
  await rows.getByRole("link").click();
  await expect(pane.locator(".architectural-text")).toHaveText(SEEDED_PERGOLA);
  await expect(parts).toHaveCount(4);
  await expect(parts.nth(0)).toContainText(
    "The association has 45 days to decide.",
  );
  await expect(parts.nth(1)).toContainText(
    "If nobody answers in time, the request counts as denied.",
  );
  await expect(parts.nth(2)).toContainText(
    "The rules ask for the colors and the materials. The request does not name them.",
  );
  await expect(parts.nth(3)).toContainText(
    "The owner looks after this part of the home.",
  );
  await card.getByRole("button", { name: "Ask for these" }).click();
  await expect(what.locator("option:checked")).toHaveText(
    "Ask for more information",
  );
  const needed = pane.getByRole("textbox", { name: "What is needed" });
  const filled = `Please send your request again and name the colors and the materials you want to use. The association's rules ask for them. They also ask for plans. If you have not given these to ${company}, please do.`;
  await expect(needed).toHaveValue(filled);
  const changed = filled.replace("They also ask", "They further ask");
  await needed.fill(changed);
  await photograph(staff, ASKED_FOR);
  await expectFitsBoth(staff, "the staff's page with the text filled in");
  expect(await recordsIt(pane)).toContain(changed);
  await expect(pane.locator(".architectural-head")).toContainText(
    "More information asked for",
  );
  // The proposed day went with the decision: nothing asks for one any more.
  await expect(card.getByRole("button")).toHaveCount(0);
  await expect(beside).toHaveCount(0);
  for (const work of [itsWork, await workOfIt()]) {
    await showsWork(staff, work);
    await expect(onWork).toHaveCount(0);
  }

  // The Audit log names both readings, and shows nothing of what they quote.
  await staff.goto("/audit");
  const log = staff.getByRole("main");
  await expect(
    log.getByText("Recorded the reading of an architectural request", {
      exact: true,
    }),
  ).toHaveCount(2);
  for (const quote of quoted) {
    expect(quote.trim().length).toBeGreaterThan(0);
    await expect(log).not.toContainText(quote.trim());
  }
}

// protects=the gate of docs/specs/m2-3-architectural-requests.md and of docs/specs/m4-8-architectural-request-agent.md, in a real browser: the two requests the demo's seed left each show what was found in the documents, in four parts with their sentences, and a person records the proposed day of one and denies it, and asks for what the other does not name with the text the page filled in and one word of their own; an owner a manager invited asks to change the outside of their home; the manager finds no day to decide by, records one that has passed and reads "Overdue" on the request, the list and Work, and a later one, and the mark goes; asks for more information, after which the owner sends the request again; records an approval, corrects it to one with conditions that rests on section 7.1 of the declaration, and the owner reads word for word what the manager was shown, with the line that it is a correction; and a day or a decision recorded by hand ends the proposed day, so that none is left on Work;
// fails_when=a seeded request has another card than its association's documents give, or its proposed day is not the days of the sentence after the day it is counted from, or not the day that is then recorded; the text filled in is not the spec's, or the owner is shown another than the person left; a proposed day still waits once a person recorded a day or a decision; the owner's home no longer leads to the page; a request is missing from the list, from Work or from the count beside the side link, or is still there once it is decided; a day that has passed is not marked in one of the three places, or a later one is; the documents' search finds no section 7.1; the owner is offered no "Send it again" or the earlier request keeps it once it was sent; what the owner reads is not what "Continue" showed, or holds the earlier record or the day to decide by; Work shows the owner's words; the Audit log shows a sentence the card quotes; a press sends another command than its own one; or a page is wider than its window at 1440 by 960 or at 390 by 844;
// no_claim=Chromium only, in the zone of UTC; three homes, three kinds and four of the six outcomes; the stand-in reads, and no model. Work shows twenty lines of a kind, so of the pergola's association, where more proposals wait, the card alone shows that its proposed day is gone. A dismissal, every refusal, a closing, a request put back and two people at once are the pages' and the server's own tests.
test("the two seeded requests are decided from what was found; then an owner asks to change their home, sends it again when asked for more, and reads a corrected approval with its conditions", async ({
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
  const { rows, beside, onWork, pane, record, what, another, decides } =
    theStaffsPage(staff);

  await decidesTheSeeded(staff, company);

  // The manager invites the owner from the association's owners page.
  await staff.goto("/associations");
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
  await expect(rows).toHaveCount(1);
  await expect(beside).toHaveText(/^1(?![0-9])/);
  await expect(rows).toContainText(person.full_name);
  await expect(rows).toContainText("No day to decide by");
  await rows.getByRole("link").click();
  await expect(staff).toHaveURL(/\/architectural-requests\/[0-9a-f-]{36}/);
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
  // Work; a later one is not. A day is proposed already, so the form opens
  // when another is asked for, and the proposed one is gone after it: Work
  // held two lines of the request, and holds one.
  const dayField = pane.getByLabel("Day to decide by");
  const stands = pane.locator(".architectural-day-stands");
  const inPane = pane
    .locator(".architectural-day")
    .getByText("Overdue", { exact: true });
  const inList = rows.getByText("Overdue", { exact: true });
  const address = new URL(staff.url()).pathname;
  await showsWork(staff);
  await expect(onWork).toHaveCount(2);
  await staff.goto(address);
  await expect(dayField).toHaveCount(0);
  await another.click();
  await dayField.fill(dayFromToday(-1));
  await pane.getByRole("button", { name: "Record the day" }).click();
  await expect(stands).toBeVisible();
  await expect(inPane).toBeVisible();
  await expect(inList).toBeVisible();
  await expect(another).toHaveCount(0);
  await showsWork(staff);
  await expect(onWork).toHaveCount(1);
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
  await showsWork(staff);
  await expect(onWork).toContainText("Decide by");
  await expect(onWork).not.toContainText("Overdue");

  // The manager asks for more, and the owner sends it again.
  await staff.goto(address);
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
  await record.click();
  await decides("Approved");
  await recordsIt(pane);
  await expect(pane.locator(".architectural-records li")).toHaveCount(1);
  await expect(another).toHaveCount(0);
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

  // Nothing waits, no request and no proposed day, and each press sent its
  // own command, with one that rejects the proposed day it made needless.
  await showsWork(staff);
  await expect(onWork).toHaveCount(0);
  await staff.goto("/architectural-requests");
  await expect(
    staff.getByText("No request waits for a decision."),
  ).toBeVisible();
  expect(posted).toEqual([
    // The roof: the proposed day recorded, and the denial.
    "approve_proposal",
    "decide_architectural_request",
    // The pergola: more information, and its proposed day.
    "decide_architectural_request",
    "reject_proposal",
    // The owner of this file: two days by hand, more information, and the
    // request sent again, approved and corrected.
    "invite_owner",
    "record_architectural_decide_by_day",
    "reject_proposal",
    "record_architectural_decide_by_day",
    "decide_architectural_request",
    "decide_architectural_request",
    "reject_proposal",
    "decide_architectural_request",
  ]);
});

// protects=a run of this file wrote its four photographs and no other;
// fails_when=one was not taken or was taken twice;
// no_claim=what a photograph shows is judged by eye.
test("the run took its four photographs", () => {
  expect(taken).toEqual(NAMES);
});

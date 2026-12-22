import { randomUUID } from "node:crypto";
import { mkdirSync, readFileSync, rmSync, statSync } from "node:fs";
import { type Browser, expect, type Page, test } from "@playwright/test";

// Two questions an owner asks in the portal: one the assistant drafts an
// answer to, which a person approves, and one a person replies to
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
// once for each database `make check` builds. Of its own
// it leaves no question that waits; the four that
// scripts/check_owner_questions.sh left before it still do.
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
// The numbers between are the vendors' invoices', whose file came first.
const THE_DRAFT = "124-owner-question-drafted-answer";
const THE_CARD = "125-agents-homeowner-assistant-card";
const NAMES = [THE_DRAFT, THE_STAFFS_PAGE, THE_OWNERS_PAGE, THE_CARD];
const taken: string[] = [];

const DOCUMENTS_FILE = "/repo/var/world/seed-1-full/documents.jsonl";
// The questions the script before this file left for a person: three with a
// drafted answer and one with none.
const LEFT_WAITING = 4;
// The assistant's card once this file has decided: three of the script's
// drafts wait; its roof and this file's pets were approved; and its two
// questions with no answer and this file's own needed a person.
const CARD: [string, string][] = [
  ["To decide", "3"],
  ["Posted with no person between", "0"],
  ["Carried out as proposed", "2"],
  ["Rejected", "0"],
  ["Stopped: a person was needed", "3"],
  ["Its owner then asked for a person", "0"],
];

const SUGGESTED = "How many pets may I keep?";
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

/** The first sentence that holds "pets" of the section "Pets" of the
 * association's documents, from the world's own file. */
function firstSentenceOnPets(): string {
  type Document = {
    association: string;
    sections: { heading: string; body: string }[];
  };
  const sections = readFileSync(DOCUMENTS_FILE, "utf8")
    .split("\n")
    .filter((line) => line !== "")
    .map((line): Document => JSON.parse(line))
    .filter((document) => document.association === ASSOCIATION_KEY)
    .flatMap((document) => document.sections)
    .filter(({ heading }) => heading === "Pets");
  expect(sections, "one section on pets").toHaveLength(1);
  const sentence = (sections[0]?.body ?? "")
    .split(/(?<=\.)\s+/)
    .find((words) => /pets/i.test(words));
  expect(sentence, "a sentence on pets").toBeTruthy();
  return sentence ?? "";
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

// protects=criterion 20 of docs/specs/m4-3-homeowner-assistant.md, in a real browser: an owner a manager invited presses a suggested question and writes one of their own; the assistant's stand-in, which calls no model, drafts an answer to the first, which waits for a person, and finds nothing for the second; the manager approves the first, reads why the second needs a person and replies; the owner reads both, the first with the section's own words; and the Agents page counts what became of the assistant's questions;
// fails_when=the owner's page does not say that an automated assistant answers, offers other than six suggested questions, or shows a draft before it was approved; the drafted answer quotes other words than the first sentence on pets of the world's documents; Approve or Reply does not leave its question finished; the list does not hold the four questions scripts/check_owner_questions.sh left waiting, before and after; the assistant's card is not the seventh of eight or its counts are other than these; or a page is wider than its window at 1440 by 960 or at 390 by 844;
// no_claim=Chromium only; the stand-in is no model; the four questions of the script are opened by nothing here.
test("an owner asks two questions, a manager approves one answer and replies to the other, and the owner reads both", async ({
  browser,
}) => {
  const { company, association, manager, home, person } = cast();
  const quotation = firstSentenceOnPets();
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

  // What the script before this file left waiting, and nothing more.
  const rows = staff.locator(".owner-question-table tbody tr");
  await expect(rows).toHaveCount(LEFT_WAITING);

  // The owner goes from their homes to the page, which says who answers.
  await owner.getByRole("link", { name: "Ask a question" }).click();
  await expect(owner).toHaveURL(/\/portal\/ask$/);
  await expect(owner.getByText("An automated assistant answers")).toBeVisible();
  await expect(
    owner.getByText("You have not asked a question yet."),
  ).toBeVisible();
  // The street stands without the zeros at its front, which the stored has.
  const street = home.street.replace(/^0+(?=[1-9])/, "");
  await expect(
    owner.getByText(`Your question is about ${street} (home ${home.label}).`),
  ).toBeVisible();

  // One suggested question, by its button, which fills the text box.
  const box = owner.getByRole("textbox", { name: "Your question" });
  const send = owner.getByRole("button", { name: "Send question" });
  const sent = owner.getByText(
    `Your question was sent to the staff of ${company}.`,
  );
  const asked = owner.locator(".ask-list > li");
  await expect(owner.locator(".ask-suggested button")).toHaveCount(6);
  await owner.getByRole("button", { name: SUGGESTED, exact: true }).click();
  await expect(box).toHaveValue(SUGGESTED);
  await send.click();
  await expect(sent).toBeVisible();
  await expect(asked).toHaveCount(1);
  // And one of their own.
  await box.fill(QUESTION);
  await send.click();
  await expect(asked).toHaveCount(2);
  await expect(sent).toBeVisible();
  // Newest first. Neither shows an answer: a person has both.
  const own = asked.filter({ hasText: QUESTION });
  const suggested = asked.filter({ hasText: SUGGESTED });
  for (const one of [own, suggested]) {
    await expect(one).toContainText(
      `Sent to the staff of ${company}. Their reply will be shown here.`,
    );
    await expect(one.locator(".assistant-answer")).toHaveCount(0);
  }

  // The manager opens the drafted answer from the list and approves it.
  await staff.reload();
  await expect(rows).toHaveCount(LEFT_WAITING + 2);
  const rowOf = (text: string) =>
    rows
      .filter({ hasText: person.full_name })
      .filter({ hasText: association })
      .filter({ hasText: text });
  await expect(rowOf(SUGGESTED)).toContainText("To decide");
  await rowOf(SUGGESTED).getByRole("link").click();
  await expect(staff).toHaveURL(/\/owner-questions\/[0-9a-f-]{36}/);
  const pane = staff.locator(".owner-question-pane");
  await expect(pane.locator(".owner-question-text")).toHaveText(SUGGESTED);
  const draft = pane.locator(".owner-question-draft");
  await expect(draft.locator("blockquote")).toHaveText(quotation);
  await expectFits(staff, "the staff's page with a drafted answer");
  await photograph(staff, THE_DRAFT);
  await staff.setViewportSize(NARROW);
  await expectFits(staff, "a drafted answer at 390 by 844");
  await staff.setViewportSize(WIDE);
  await draft.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(pane.locator(".owner-question-posted blockquote")).toHaveText(
    quotation,
  );
  await expect(draft).toHaveCount(0);
  await expect(rows).toHaveCount(LEFT_WAITING + 1);

  // The other is on Work, which names it by its home and holds none of its
  // text, and which leads to its own address.
  await staff.goto("/work");
  const waits = staff
    .locator('main a[href^="/owner-questions/"]')
    .filter({ hasText: home.label });
  await expect(waits.first()).toBeVisible();
  await expect(staff.getByRole("main")).not.toContainText(QUESTION);
  await staff.goto("/owner-questions");
  await rowOf(QUESTION).getByRole("link").click();
  await expect(
    pane.getByRole("heading", { name: `Question from ${person.full_name}` }),
  ).toBeVisible();
  await expect(pane.locator(".owner-question-text")).toHaveText(QUESTION);
  await expect(
    pane.getByText("The assistant found nothing that answers this."),
  ).toBeVisible();
  await expectFits(staff, "the staff's page with a question that waits");
  await photograph(staff, THE_STAFFS_PAGE);
  await staff.setViewportSize(NARROW);
  await expectFits(staff, "the staff's page at 390 by 844");
  await staff.setViewportSize(WIDE);

  await pane.getByRole("textbox", { name: "Your reply" }).fill(REPLY);
  await pane.getByRole("button", { name: "Reply", exact: true }).click();
  await expect(pane.locator(".owner-question-reply")).toHaveText(REPLY);
  await expect(pane.getByRole("textbox")).toHaveCount(0);
  // Nothing this file asked waits.
  await expect(rows).toHaveCount(LEFT_WAITING);

  // The owner reads both where they asked.
  await owner.reload();
  await expect(asked).toHaveCount(2);
  await expect(suggested.locator("blockquote")).toHaveText(quotation);
  await expect(
    suggested.getByRole("button", { name: "Ask a person" }),
  ).toBeVisible();
  await expect(own).toContainText(`Reply from the staff of ${company}, `);
  await expect(own.locator(".ask-reply .ask-words")).toHaveText(REPLY);
  await expectFits(owner, "the owner's page with an answer and a reply");
  await photograph(owner, THE_OWNERS_PAGE);
  await owner.setViewportSize(NARROW);
  await expectFits(owner, "the owner's page at 390 by 844");
  await expect(send).toBeVisible();

  // The assistant's card, the seventh of eight: the script's six questions and
  // these two.
  await staff.goto("/agents");
  const cards = staff.locator("main section.agent-card");
  await expect(cards).toHaveCount(8);
  await expect(cards.nth(6).locator("h3")).toHaveText("Homeowner assistant");
  const counts = cards.nth(6).locator("dl > div");
  await expect(counts).toHaveCount(CARD.length);
  for (const [place, [label, count]] of CARD.entries()) {
    await expect(counts.nth(place).locator("dt")).toHaveText(label);
    await expect(counts.nth(place).locator("dd")).toHaveText(count);
  }
  await expectFits(staff, "the Agents page");
  await photograph(staff, THE_CARD);
});

// The photographs a run wrote are the four named above.
test("the run took the four photographs it names", () => {
  expect(taken).toEqual(NAMES);
});

import { mkdirSync, rmSync, statSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  type AnyKind,
  association,
  chooseReadingRows,
  chooseUpkeepRows,
  companyName,
  dayInWords,
  dayOfALetter,
  type Home,
  managerEmail,
  type RuleInForce,
  ruleInForce,
  SIX_KINDS,
  UPKEEP_KINDS,
  type UpkeepKind,
  upkeepLeftWaiting,
  upkeepRound,
  upkeepRuleOf,
  weekdayInWords,
} from "../e2e/inspections-rows";
import { actorCell, inPattern, labelOf } from "../e2e/zz-names-file";
import { associationPath } from "../e2e/zz-staff";

// Three more kinds for the inspections, weeds, mildew and the mailbox, in
// a real browser (docs/specs/m4-7-3-three-more-kinds.md, "The pages and
// the browser file", and acceptance criteria 22 and 23).
//
// It runs alone, by `playwright.kinds.config.ts`, after every file under
// `e2e/`, after the close desk's file, the Inspection agent's and the
// owners' emails', and after `scripts/check_more_kinds.sh` has loaded the
// world's second files and has had the Inspection agent read their round
// with a stand-in for the model: the standards of upkeep of every
// association that has them, a rule line for each of the three new kinds
// that cites its section of them, and for `assoc-001` one more round, of
// the fifty homes after its first hundred, with 50 readings, 38 with
// nothing found, 11 photographs with a finding proposed and 1 that needs
// a person, and 12 proposed findings that wait: 3 of weeds, 4 of mildew,
// 4 of the mailbox and 1 of the lawn. The files that run before it meet
// six cards on the Rules view, three of them with no rule recorded, and
// never a line of a new kind. One browser file runs after it, the invoice
// inbox's own, which opens no inspection.
//
// As the manager the world assigns that association, in the order of the
// spec's six parts, one test each: the Rules view, with six kinds and
// under each new one its section's own text; the round, by its day,
// against the world's second file, and the photograph that holds two
// proposed findings; a proposed finding of each new kind approved beside
// its picture and its rule's text, which opens three violations; a notice
// for the violation of mildew, whose letter is its draft; the three
// kinds' names in the Audit log; and the Rules view and the round at 390
// by 844.
//
// Two of the parts change rows that can never be changed back, of homes
// of that one round alone, the fifty after the first hundred:
//
// - Part 3 approves three proposed findings, one of each new kind, each
//   on a photograph that holds that one proposal: three findings are
//   recorded as the manager's, and each opens a violation of its home.
// - Part 4 makes notice 1 of the violation of mildew.
//
// So the file leaves the round with 3 photographs that hold a finding, 9
// proposed findings on 8 photographs and 1 photograph that needs a person
// still waiting, and three violations more: one of mildew with a notice,
// and one of weeds and one of the mailbox that wait for theirs. The
// photograph with two proposed findings is read and left as it is. Parts
// 1, 2, 5 and 6 read, and send nothing. Like the other browser files that
// issue commands, this one passes once for each database `make check`
// builds, and its tests rest on each other in the order they are written.
//
// Which rows it changes is `e2e/inspections-rows.ts`'s to say, from the
// world's files alone, `inspections-2.jsonl`, `documents-2.jsonl` and
// `world.json`; what a page should say is taken from those files and from
// the words the spec writes out, and never from the page, but for the
// sentence of a proposed finding, which is the stand-in's own and is read
// once, before it is approved, to hold the finding, the violation and
// the letter to it. No home's label, no number and no text of a section
// is written here.
const WIDE = { width: 1440, height: 960 };
const TELEPHONE = { width: 390, height: 844 };

// A picture the world draws, as a browser decodes it.
const PICTURE = { width: 800, height: 600 };

const LOOK_DIR = "/repo/var/look";

// The four photographs this file writes, numbered after the last of the
// look's own, in the order they are taken: the Rules view with six kinds,
// the round as it opens, a photograph of the second drawing with its two
// proposed findings, and the letter of the notice.
const THE_RULES = "112-rules-six-kinds";
const THE_ROUND = "113-round-of-may";
const TWO_PROPOSED = "114-photograph-two-proposed-findings";
const THE_NOTICE = "115-notice-about-mildew";
const NAMES = [THE_RULES, THE_ROUND, TWO_PROPOSED, THE_NOTICE];

// The photographs this run has taken, by name.
const taken: string[] = [];

// The sentence of the proposed finding this run approved for each new
// kind, as the page showed it before the approval.
const seenBefore = new Map<UpkeepKind, string>();

// The names of the six kinds on a page, and for each new kind the
// product's words under its name and the words a letter has for it after
// "about" (the spec's "The six kinds").
const KIND_NAME: Record<AnyKind, string> = {
  lawn: "Lawn",
  trash_containers: "Trash containers",
  vehicles: "Vehicles",
  weeds: "Weeds",
  mildew: "Mildew",
  mailbox: "Mailbox",
};
const WORDS: Record<UpkeepKind, string> = {
  weeds:
    "Weeds in the walk and the driveway of a home, where the owner keeps them.",
  mildew:
    "Mildew and stains on the outside walls of a home, where the owner keeps them.",
  mailbox: "A home's mailbox and its post.",
};
const ABOUT: Record<UpkeepKind, string> = {
  weeds: "weeds",
  mildew: "mildew",
  mailbox: "the mailbox",
};

// What the title of every association's standards begins with, before the
// association's name (the spec's "The world's second files").
const STANDARDS = "Standards for the Upkeep of Homes of";

// What the spec says of the second file's round for seed 1 at full scale:
// its day, its photographs, and what the agent's reading leaves.
const SPEC = {
  walkedOn: "2025-05-12",
  photographs: 50,
  nothingFound: 38,
  withAFindingProposed: 11,
  needAPerson: 1,
  // The proposed findings by kind, in the order of the six.
  findings: [1, 0, 0, 3, 4, 4],
};

// The name the runner gives its agent, and the model that read: the
// stand-in.
const AGENT = "Inspection agent";
const MODEL = "stand-in";

// The words of a reading, and the stand-in's reason for a covered picture.
const READ_BY = "Read by the Inspection agent:";
const SOMETHING_FOUND = `${READ_BY} something found.`;
const NOTHING_FOUND = `${READ_BY} nothing found.`;
const HANDED_OVER = `${READ_BY} handed to a person.`;
const COVERED = "The yard and the driveway cannot be seen.";
// What stands before a proposed finding's sentence, on a line of its own.
const AGENTS_OBSERVATION = "The agent's observation:";

// The days of the notice this file makes: two days after the round, with
// fourteen days to put the wall right, as the world's company dates its
// own.
const NOTICE_DATE = "2025-05-14";
const CURE_BY = "2025-05-28";

// What the page sends for an approval and for a notice, each answered 200.
const APPROVED = "POST /api/commands/approve_proposal 200";
const NOTICE_MADE = "POST /api/commands/make_violation_notice 200";

// Every photograph is taken in the zone of Los Angeles, as the look's are
// (look rule 10): a card of a rule and a pane show a time of day.
test.use({ viewport: WIDE, timezoneId: "America/Los_Angeles" });

/** Sign in as a staff member of the world; the page is then the
 * associations. */
async function signIn(page: Page, email: string): Promise<void> {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  await page.goto("/signin");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
}

/** What the page's session is answered at an address of the API. */
async function ask<Answer>(page: Page, address: string): Promise<Answer> {
  const response = await page.request.get(address);
  expect(response.status(), address).toBe(200);
  return response.json();
}

/** Everything a page sends that is neither a GET nor the sign-in, in
 * order, each with the status it was answered with. */
function watchSent(page: Page): string[] {
  const answered: string[] = [];
  page.on("response", (response) => {
    const method = response.request().method();
    const path = new URL(response.url()).pathname;
    if (method !== "GET" && path !== "/api/auth/login") {
      answered.push(`${method} ${path} ${response.status()}`);
    }
  });
  return answered;
}

/** An address as the end of the page's own, for `toHaveURL`. */
function at(address: string): RegExp {
  return new RegExp(`${inPattern(address)}$`);
}

function heading(page: Page, name: string, level = 1): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name, exact: true, level });
}

/** The three links under the page's title. */
function views(page: Page): Locator {
  return page
    .getByRole("main")
    .getByRole("navigation", { name: "Inspections", exact: true });
}

/** The links among the three that are marked as the view a person is in. */
function marked(page: Page): Locator {
  return views(page).locator('a[aria-current="page"]');
}

/** The pane beside a list: an open photograph, or an open violation. */
function paneOf(page: Page): Locator {
  return page.getByRole("main").locator(".inspection-pane");
}

/** The texts of what a locator finds, in order. */
function texts(found: Locator): Promise<string[]> {
  return found.evaluateAll((elements) =>
    elements.map((element) => (element.textContent ?? "").trim()),
  );
}

/** The cells of a table's rows, row by row. */
function cellsOf(table: Locator): Promise<string[][]> {
  return table
    .locator("tbody tr")
    .evaluateAll((rows) =>
      rows.map((row) =>
        Array.from(row.querySelectorAll("th, td"), (cell) =>
          (cell.textContent ?? "").trim(),
        ),
      ),
    );
}

/** The document is no wider than the window, which is as wide as it was
 * set: nothing moves the page sideways (look rule 6). */
async function expectNoSidewaysScroll(
  page: Page,
  size: { width: number },
  where: string,
): Promise<void> {
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window, where).toBe(size.width);
  expect(widths.document, where).toBeLessThanOrEqual(widths.window);
}

/** A picture arrived and is what the world drew: the browser has decoded
 * it, to 800 by 600 pixels, and its element holds the stored width and
 * height. A picture that did not load is complete with no width, and
 * fails here. */
async function expectDecoded(picture: Locator, where: string): Promise<void> {
  await expect(picture, where).toHaveCount(1);
  await expect
    .poll(
      () =>
        picture.evaluate((image: HTMLImageElement) => ({
          complete: image.complete,
          width: image.naturalWidth,
          height: image.naturalHeight,
        })),
      { message: where },
    )
    .toEqual({ complete: true, ...PICTURE });
  await expect(picture, where).toHaveAttribute("width", String(PICTURE.width));
  await expect(picture, where).toHaveAttribute(
    "height",
    String(PICTURE.height),
  );
}

/** A picture is drawn no wider than what holds it, and as it was drawn:
 * four wide to three tall. */
async function expectDrawnInside(
  picture: Locator,
  around: Locator,
  where: string,
): Promise<void> {
  const drawn = await picture.boundingBox();
  const held = await around.boundingBox();
  expect(drawn, where).not.toBeNull();
  expect(held, where).not.toBeNull();
  const [x, width, height] = [
    drawn?.x ?? 0,
    drawn?.width ?? 0,
    drawn?.height ?? 0,
  ];
  expect(width, where).toBeGreaterThan(0);
  expect(x, where).toBeGreaterThanOrEqual((held?.x ?? 0) - 0.5);
  expect(x + width, where).toBeLessThanOrEqual(
    (held?.x ?? 0) + (held?.width ?? 0) + 0.5,
  );
  // Within a pixel of three quarters of its width.
  expect(
    Math.abs(width * (PICTURE.height / PICTURE.width) - height),
    where,
  ).toBeLessThanOrEqual(1);
}

/** The alternative text of a home's picture of a day. */
function pictureOf(home: { label: string; street: string }, day: string) {
  return `Photograph of ${home.label}, ${home.street}, taken on ${dayInWords(day)}`;
}

/** The rounds of the association, by the page's own address. */
async function openRounds(page: Page, under: string): Promise<Locator> {
  await page.goto(`${under}/inspections`);
  await expect(heading(page, "Inspections")).toBeVisible();
  const table = page
    .getByRole("main")
    .getByRole("table", { name: "Rounds", exact: true });
  await expect(table).toBeVisible();
  return table;
}

/** A round, opened from the list of the rounds by its day. Returns its
 * address. */
async function openRound(
  page: Page,
  under: string,
  day: string,
): Promise<string> {
  const table = await openRounds(page, under);
  await table.getByRole("link", { name: dayInWords(day), exact: true }).click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/inspections/rounds/[0-9a-f-]{36}$`),
  );
  await expect(heading(page, `Round of ${dayInWords(day)}`, 2)).toBeVisible();
  return new URL(page.url()).pathname;
}

/** The filter of a round's list. */
function showOf(page: Page): Locator {
  return page
    .getByRole("main")
    .getByRole("combobox", { name: "Show", exact: true });
}

/** A round's list under a choice of its filter, chosen in the page. */
async function underShow(page: Page, words: string): Promise<void> {
  await showOf(page).selectOption({ label: words });
  await expect(showOf(page).locator("option:checked")).toHaveText(words);
}

/** The rows of a round's list. */
function photographRows(page: Page): Locator {
  return page
    .getByRole("main")
    .locator("table.inspection-photographs tbody tr");
}

/** The row of a round's list that holds a home, loading more of the list
 * while the row is not there and there is more. */
async function rowOfHome(page: Page, label: string): Promise<Locator> {
  const rows = photographRows(page);
  await expect(rows.first()).toBeVisible();
  const row = rows.filter({
    has: page.getByRole("link", { name: label, exact: true }),
  });
  const more = page
    .getByRole("main")
    .getByRole("button", { name: "Load more", exact: true });
  while ((await row.count()) === 0 && (await more.count()) > 0) {
    const before = await rows.count();
    await more.click();
    await expect.poll(() => rows.count()).toBeGreaterThan(before);
  }
  await expect(row).toHaveCount(1);
  return row;
}

/** A home's photograph of a round, opened beside the list by the home's
 * label. Returns its pane. */
async function openPhotograph(page: Page, home: Home): Promise<Locator> {
  const row = await rowOfHome(page, home.label);
  await row.getByRole("link", { name: home.label, exact: true }).click();
  await expect(page).toHaveURL(/[?&]photograph=[0-9a-f-]{36}$/);
  const pane = paneOf(page);
  await expect(
    pane.getByRole("heading", {
      name: `${home.label}, ${home.street}`,
      exact: true,
      level: 3,
    }),
  ).toBeVisible();
  return pane;
}

/** The state of the photograph a pane shows, as its pill. */
function stateOf(pane: Locator): Locator {
  return pane.locator(".inspection-photograph-state .pill");
}

/** What a row of a round's list says of the agent's reading: its parts,
 * each a text of its own, in their order. */
function readingOfRow(row: Locator): Locator {
  return row.locator(".inspection-row-reading > span");
}

/** What a pane says of the agent's reading: the parts of its first line. */
function readingOfPane(pane: Locator): Locator {
  return pane.locator(".inspection-reading .inspection-reading-line > span");
}

/** The proposed finding of a kind that waits on the photograph a pane
 * shows. */
function proposalOf(pane: Locator, kind: AnyKind): Locator {
  return pane.locator(".inspection-proposal").filter({
    has: pane.page().locator(".inspection-finding-kind", {
      hasText: new RegExp(`^${inPattern(KIND_NAME[kind])}$`),
    }),
  });
}

/** The card of a kind on the Rules view: a region named by the kind. */
function cardOf(page: Page, kind: AnyKind): Locator {
  return page
    .getByRole("main")
    .getByRole("region", { name: KIND_NAME[kind], exact: true });
}

/** The row of the violations' list for a home and a kind. */
function violationRow(
  page: Page,
  home: { label: string },
  kind: AnyKind,
): Locator {
  return page
    .getByRole("main")
    .locator("table.inspection-violations tbody tr")
    .filter({ has: page.getByRole("link", { name: home.label, exact: true }) })
    .filter({
      has: page.getByRole("cell", { name: KIND_NAME[kind], exact: true }),
    });
}

/** The rule of a kind as a card, a pane and a proposal show it: its
 * source on one line, the cited document's title as a link to that
 * document, then the section's number and heading, and under it the
 * section's own text, with no amendment in the section's place. */
async function expectRuleText(
  within: Locator,
  rule: RuleInForce,
  under: string,
): Promise<void> {
  const text = within.locator(".inspection-rule-text");
  const source = text.locator(".inspection-rule-source");
  await expect(source).toHaveText(
    `${rule.documentTitle}, section ${rule.number}, ${rule.heading}`,
  );
  await expect(
    source.getByRole("link", { name: rule.documentTitle, exact: true }),
  ).toHaveAttribute("href", new RegExp(`^${under}/documents/[0-9a-f-]{36}$`));
  await expect(text.locator(".inspection-rule-body")).toHaveText(rule.body);
  await expect(text.locator(".inspection-rule-replaced")).toHaveCount(0);
}

/** What a pane says the agent's reading was held against: the six kinds,
 * each with the number of the section its line cites, and no word that a
 * rule has changed since. */
async function expectReadAgainstTheSix(pane: Locator): Promise<void> {
  const reading = pane.locator(".inspection-reading");
  await expect(readingOfPane(pane)).toHaveText([SOMETHING_FOUND]);
  await expect(reading.locator(".inspection-reading-model")).toHaveText(MODEL);
  await expect(reading.locator(".inspection-reading-against")).toHaveText(
    "Read against:",
  );
  await expect(reading.locator("li.inspection-reading-rule")).toHaveText(
    SIX_KINDS.map(
      (kind) => `${KIND_NAME[kind]}, section ${ruleInForce(kind).number}`,
    ),
  );
  await expect(pane.locator(".inspection-reading-changed")).toHaveCount(0);
}

/** One proposed finding as a pane shows it: the kind, that kind's rule
 * with its section's own text, the words that say whose sentence
 * follows, directly before the sentence, who proposed it and the two
 * buttons. Returns the sentence, which is the stand-in's own. */
async function expectProposal(
  proposal: Locator,
  kind: AnyKind,
  under: string,
): Promise<string> {
  await expect(proposal).toHaveCount(1);
  await expect(proposal.locator(".inspection-finding-kind")).toHaveText(
    KIND_NAME[kind],
  );
  await expectRuleText(proposal, ruleInForce(kind), under);
  await expect(proposal.locator(".inspection-reading-against")).toHaveText(
    AGENTS_OBSERVATION,
  );
  expect(
    await proposal
      .locator(".inspection-finding-seen")
      .evaluate((sentence) => sentence.previousElementSibling?.textContent),
  ).toBe(AGENTS_OBSERVATION);
  const seen = (
    (await proposal.locator(".inspection-finding-seen").textContent()) ?? ""
  ).trim();
  expect(seen.length, KIND_NAME[kind]).toBeGreaterThan(0);
  expect(seen.length, KIND_NAME[kind]).toBeLessThanOrEqual(300);
  await expect(proposal.locator(".inspection-finding-by")).toHaveText(
    `Proposed by ${AGENT}`,
  );
  await expect(proposal.getByRole("button")).toHaveText(["Approve", "Reject"]);
  return seen;
}

/**
 * The letter of a first notice of a new kind, paragraph by paragraph, as
 * the first piece's spec writes it out under "The letter", from the
 * world's own files: who writes and on whose behalf, the day, the home,
 * the notice's number and what it is about, what was seen and when, the
 * rule's section with its source, the day to put it right by, and the
 * last line.
 */
function firstNotice(
  kind: UpkeepKind,
  home: { label: string; street: string },
  seenOn: string,
  seen: string,
): string[] {
  const company = companyName();
  const walked = association();
  const rule = upkeepRuleOf(kind);
  return [
    `${company}\nOn behalf of ${walked.name}`,
    dayOfALetter(NOTICE_DATE),
    `To the owner of ${home.label}, ${home.street}, ${walked.city} ${walked.postalCode}`,
    `Notice 1 about ${ABOUT[kind]}`,
    `On ${dayOfALetter(seenOn)}, during an inspection of the community, this was seen at the home: ${seen}`,
    `${rule.documentTitle}, section ${rule.number}, ${rule.heading}, says:`,
    rule.body,
    `Please put this right by ${dayOfALetter(CURE_BY)}.`,
    `If you have put it right already, or if you believe this notice is a mistake, contact ${company}.`,
  ];
}

/** The paragraphs of a letter a page draws, each as its text stands, a
 * line break inside one among it. */
function paragraphsOf(within: Locator): Promise<string[]> {
  return within
    .locator(".inspection-letter-text p")
    .evaluateAll((paragraphs) =>
      paragraphs.map((paragraph) => paragraph.textContent ?? ""),
    );
}

/** Photograph the whole page into var/look/ under `name`, over what is
 * there, once the header of the association and the four counts beside
 * the side links have arrived, so that a run's pictures are a run's. */
async function photograph(page: Page, name: string): Promise<void> {
  await expect(
    page
      .getByRole("region", { name: "Association in view", exact: true })
      .getByRole("heading", { name: association().name, exact: true }),
  ).toBeVisible();
  await expect(
    page
      .getByRole("navigation", { name: "Main", exact: true })
      .locator(".place-count"),
  ).toHaveCount(4);
  mkdirSync(LOOK_DIR, { recursive: true });
  const path = `${LOOK_DIR}/${name}.png`;
  // An older run's file is taken away first, so that a photograph that
  // could not be written is not mistaken for one that was.
  rmSync(path, { force: true });
  // From the page's top: a press further down has moved the window there.
  // And with the pointer out of the page's rows: where it last pressed, a
  // row would be drawn as one a person points at.
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.mouse.move(0, 0);
  await page.screenshot({ path, fullPage: true });
  expect(statSync(path).size, name).toBeGreaterThan(0);
  taken.push(name);
}

/** The homes of a list, by their labels, in the list's order. */
function labels(homes: Home[]): string[] {
  return homes.map((home) => home.label);
}

/** The homes whose photograph of the round is not finished as the agent
 * left it, by label: the one that needs a person and those with a finding
 * proposed, each with the words of its state and of its reading. A
 * photograph with two findings proposed is one row. */
function notFinished(): { home: Home; state: string; reading: string[] }[] {
  const round = upkeepRound();
  const rows = [
    ...round.covered.map((home) => ({
      home,
      state: "Needs a person",
      reading: [HANDED_OVER, COVERED],
    })),
    ...round.findings
      .filter(
        (finding, place, all) =>
          all.findIndex((one) => one.home.key === finding.home.key) === place,
      )
      .map(({ home }) => ({
        home,
        state: "Finding proposed",
        reading: [SOMETHING_FOUND],
      })),
  ];
  return rows.sort((one, other) =>
    one.home.label < other.home.label ? -1 : 1,
  );
}

// protects=part 1 of the piece's browser file, and criterion 22 for the Rules view: a manager reads six kinds under Rules, in the product's order, each with the line that stands; the three new ones each cite their own section of the association's standards of upkeep, the document's title as a link to that document, then the section's number and heading, and under it the section's own text, as `documents-2.jsonl` holds it; and the form that records a rule line offers the six and asks no pickup day for a new kind;
// fails_when=the view does not draw six cards, or draws them in another order than Lawn, Trash containers, Vehicles, Weeds, Mildew, Mailbox; a card says that no rule is recorded, reads as withdrawn, or holds another title, section number, heading or text than the world's files give its kind, a text cut short among them; the title is no link to a document of the association; a new card lacks the product's words for its kind, shows a pickup day, is recorded by the manager, or the three do not cite three sections of one document whose title is "Standards for the Upkeep of Homes of" and the association's name; Trash containers lacks the weekday of the first file; the form's Kind does not offer the six in their order after "Choose a kind", does not list the standards with the section of the mailbox, asks a pickup day for the mailbox, or does not close on Cancel and return the keyboard's place to its button; the page is wider than the window; the photograph of the view cannot be written; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960; `assoc-001` of seed 1, which has a rule on walls; who recorded the first three lines is the earlier files' to hold; a line that is withdrawn and a replaced section are the page tests'. It sends nothing, and reads the same on every run.
test("a manager reads six kinds under Rules, the three new ones each citing its section of the standards of upkeep with the section's own text", async ({
  page,
}) => {
  const sent = watchSent(page);
  const manager = labelOf(managerEmail());
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  await page.goto(`${under}/inspections`);
  await views(page).getByRole("link", { name: "Rules", exact: true }).click();
  await expect(page).toHaveURL(at(`${under}/inspections/rules`));
  await expect(marked(page)).toHaveText(["Rules"]);

  // Six cards, in the order of the kinds, and each holds a line.
  expect(SIX_KINDS).toHaveLength(6);
  const cards = main.locator("section.inspection-rule");
  await expect(cards).toHaveCount(SIX_KINDS.length);
  await expect(main.getByRole("region")).toHaveCount(SIX_KINDS.length);
  await expect(cards.locator("h2")).toHaveText(
    SIX_KINDS.map((kind) => KIND_NAME[kind]),
  );
  await expect(main.locator(".inspection-rule-none")).toHaveCount(0);
  await expect(main.locator(".inspection-rule-body")).toHaveCount(
    SIX_KINDS.length,
  );
  for (const kind of SIX_KINDS) {
    const rule = ruleInForce(kind);
    const card = cardOf(page, kind);
    await expectRuleText(card, rule, under);
    if (rule.pickupWeekday === null) {
      await expect(card.locator(".inspection-rule-pickup")).toHaveCount(0);
    } else {
      await expect(card.locator(".inspection-rule-pickup")).toHaveText(
        `Collected on ${weekdayInWords(rule.pickupWeekday)}`,
      );
    }
    await expect(card.locator(".inspection-rule-withdrawn")).toHaveCount(0);
  }

  // The three new kinds: the product's words under the name, a section
  // each of the one document of the standards, no pickup day, and a line
  // the world's company recorded: no person did.
  const title = `${STANDARDS} ${association().name}`;
  const documents = new Set<string>();
  const sections = new Set<string>();
  for (const kind of UPKEEP_KINDS) {
    const rule = upkeepRuleOf(kind);
    const card = cardOf(page, kind);
    expect(rule.documentTitle, kind).toBe(title);
    expect(rule.pickupWeekday, kind).toBeNull();
    await expect(card.locator(".inspection-rule-words")).toHaveText(
      WORDS[kind],
    );
    documents.add(
      (await card
        .locator(".inspection-rule-source")
        .getByRole("link", { name: title, exact: true })
        .getAttribute("href")) ?? "",
    );
    sections.add(rule.number);
    await expect(card.locator(".inspection-rule-recorded")).not.toContainText(
      manager,
    );
  }
  expect(documents.size).toBe(1);
  expect(sections.size).toBe(UPKEEP_KINDS.length);
  await expectNoSidewaysScroll(page, WIDE, "the rules");
  await photograph(page, THE_RULES);

  // The form behind Record a rule offers the six, and asks no pickup day
  // for a new kind. It is cancelled.
  const mailbox = upkeepRuleOf("mailbox");
  const opener = main.getByRole("button", {
    name: "Record a rule",
    exact: true,
  });
  const form = main.locator("form.inspection-form");
  await opener.click();
  const field = form.getByRole("combobox", { name: "Kind", exact: true });
  await expect(field).toBeFocused();
  await expect(field.locator("option")).toHaveText([
    "Choose a kind",
    ...SIX_KINDS.map((kind) => KIND_NAME[kind]),
  ]);
  await field.selectOption({ label: KIND_NAME.mailbox });
  await form
    .getByRole("combobox", { name: "Document", exact: true })
    .selectOption({ label: mailbox.documentTitle });
  await form
    .getByRole("combobox", { name: "Section", exact: true })
    .selectOption({ label: `${mailbox.number} ${mailbox.heading}` });
  await expect(
    form.getByRole("combobox", { name: "Pickup day", exact: true }),
  ).toHaveCount(0);
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(opener).toBeFocused();

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=part 2: a manager opens the round of the world's second file by its day and reads it as the agent's reading left it, against the counts the spec states and that file gives: the rounds' table holds the day with 50 photographs and none with a finding; the round opens on what is not finished, the one photograph that needs a person and the eleven with a finding proposed, each with the words of its state and of the agent's reading, and every state stands under its own choice; and the photograph that holds two proposed findings shows both beside its picture, of mildew and of the mailbox, each with its rule's own text;
// fails_when=the helper's reading of `inspections-2.jsonl` does not come to the round of 2025-05-12 with 50 photographs, 12 findings proposed on 11 photographs, 1 of the lawn, 3 of weeds, 4 of mildew and 4 of the mailbox, 1 covered picture and 38 with nothing found; the rounds' table does not begin with that day, 50 and 0; the round does not open on "Not finished"; its rows are not those twelve homes in the order of their labels, each with its street, its state's words and the reading's words, with the reason of a covered picture; a row holds a finding; a caution stands above the list though every reading was held against the six rule lines that stand; "Needs a person" does not hold the one, "Finding proposed" the eleven, "Not read" none, "Nothing found" the 38, each read by the agent with nothing found, "Finding recorded" none, or "All" the fifty; the choice is not kept in the address; the photograph with two proposals does not open beside the list with its row marked, lacks its picture decoded to 800 by 600 with its stored size and its alternative text, the agent's reading with the stand-in's name and the six kinds it was read against, or says that a rule has changed since; it does not hold exactly two proposals, of mildew and of the mailbox, each with its kind, its rule's source and text from the world's files, a sentence of its own of at most 300 characters after the words that call it the agent's, "Proposed by Inspection agent" and Approve and Reject; it reads another state than "Finding proposed", holds a finding or offers Mark as looked at; the page is wider than the window; a photograph of the two cannot be written; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960; `assoc-001` of seed 1, one round, read by a stand-in that is no model; the order of the two proposals in the pane is not held; what the round shows of a reading held against a rule line that changed since is the page tests'. It sends nothing, and reads the same until the next test decides something.
test("a manager reads the round of the second file as the agent's reading left it, and opens the photograph that holds two proposed findings", async ({
  page,
}) => {
  const sent = watchSent(page);
  const round = upkeepRound();
  const { both } = chooseUpkeepRows();
  // What the spec says the agent leaves of the round, written out.
  expect(round.walkedOn).toBe(SPEC.walkedOn);
  expect(round.photographs).toBe(SPEC.photographs);
  expect(
    SIX_KINDS.map(
      (kind) => round.findings.filter((one) => one.kind === kind).length,
    ),
  ).toEqual(SPEC.findings);
  expect(round.findings).toHaveLength(12);
  expect(new Set(round.findings.map((one) => one.home.key)).size).toBe(
    SPEC.withAFindingProposed,
  );
  expect(round.covered).toHaveLength(SPEC.needAPerson);
  expect(round.nothingFound).toHaveLength(SPEC.nothingFound);
  const expected = notFinished();
  expect(expected).toHaveLength(12);
  expect(both.kinds).toEqual(["mildew", "mailbox"]);

  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The rounds: the latest first, which is the second file's, with its
  // fifty photographs and none that holds a finding.
  const table = await openRounds(page, under);
  await expect
    .poll(async () => (await cellsOf(table))[0])
    .toEqual([dayInWords(round.walkedOn), String(round.photographs), "0"]);

  // The round opens on what is not finished: the photograph that needs a
  // person and those with a finding proposed, by their homes' labels.
  const address = await openRound(page, under, round.walkedOn);
  const show = showOf(page);
  await expect(show.locator("option")).toHaveText([
    "Not finished",
    "Needs a person",
    "Finding proposed",
    "Not read",
    "Nothing found",
    "Finding recorded",
    "All",
  ]);
  await expect(show.locator("option:checked")).toHaveText("Not finished");
  const rows = photographRows(page);
  await expect(rows).toHaveCount(expected.length);
  expect(await texts(rows.locator("a.row-link"))).toEqual(
    expected.map((one) => one.home.label),
  );
  for (const [place, wanted] of expected.entries()) {
    const row = rows.nth(place);
    const where = `the row of ${wanted.home.label}`;
    await expect(row.locator(".inspection-street"), where).toHaveText(
      wanted.home.street,
    );
    await expect(row.locator(".inspection-row-state .pill"), where).toHaveText(
      wanted.state,
    );
    await expect(readingOfRow(row), where).toHaveText(wanted.reading);
    // A proposed finding is no finding: the row holds none.
    await expect(row.locator(".inspection-finding"), where).toHaveCount(0);
  }
  // Every reading was held against the six rule lines that stand: the
  // round says nothing above its list.
  await expect(main.locator(".inspection-round-caution")).toHaveCount(0);
  await expectNoSidewaysScroll(page, WIDE, "the round as it opens");
  await photograph(page, THE_ROUND);

  // Each state under its own choice, which the address keeps.
  await underShow(page, "Needs a person");
  await expect(page).toHaveURL(at(`${address}?state=needs_person`));
  await expect(rows).toHaveCount(round.covered.length);
  expect(await texts(rows.locator("a.row-link"))).toEqual(
    labels(round.covered),
  );

  await underShow(page, "Finding proposed");
  await expect(page).toHaveURL(at(`${address}?state=finding_proposed`));
  const proposed = expected.filter((one) => one.state === "Finding proposed");
  await expect(rows).toHaveCount(proposed.length);
  expect(await texts(rows.locator("a.row-link"))).toEqual(
    proposed.map((one) => one.home.label),
  );

  // Nothing is left unread: the agent read every photograph.
  await underShow(page, "Not read");
  await expect(page).toHaveURL(at(`${address}?state=not_read`));
  await expect(main.getByText("No photograph to show.")).toBeVisible();
  await expect(rows).toHaveCount(0);

  // Nothing found: each is the agent's reading, said as the agent's.
  await underShow(page, "Nothing found");
  await expect(page).toHaveURL(at(`${address}?state=nothing_found`));
  await expect(rows).toHaveCount(round.nothingFound.length);
  expect(await texts(rows.locator("a.row-link"))).toEqual(
    labels(round.nothingFound),
  );
  expect(await texts(rows.locator(".inspection-row-state .pill"))).toEqual(
    round.nothingFound.map(() => "Nothing found"),
  );
  expect(await texts(rows.locator(".inspection-row-reading"))).toEqual(
    round.nothingFound.map(() => NOTHING_FOUND),
  );

  // No finding is recorded yet: nothing of the round is carried out.
  await underShow(page, "Finding recorded");
  await expect(page).toHaveURL(at(`${address}?state=finding_recorded`));
  await expect(main.getByText("No photograph to show.")).toBeVisible();
  await expect(rows).toHaveCount(0);

  await underShow(page, "All");
  await expect(page).toHaveURL(at(`${address}?state=all`));
  await expect(rows).toHaveCount(round.photographs);

  // The photograph that holds two proposed findings, opened beside the
  // list of what is not finished.
  await underShow(page, "Not finished");
  await expect(rows).toHaveCount(expected.length);
  const pane = await openPhotograph(page, both.home);
  await expect(main.locator("tr.chosen a.row-link")).toHaveText([
    both.home.label,
  ]);
  const picture = pane.locator("img.inspection-picture");
  await expectDecoded(picture, "the photograph with two proposed findings");
  await expect(picture).toHaveAttribute(
    "alt",
    pictureOf(both.home, round.walkedOn),
  );
  await expectDrawnInside(picture, pane, "the photograph in its pane");
  await expectReadAgainstTheSix(pane);
  await expect(pane.locator(".inspection-proposal")).toHaveCount(
    both.kinds.length,
  );
  const sentences: string[] = [];
  for (const kind of both.kinds) {
    sentences.push(await expectProposal(proposalOf(pane, kind), kind, under));
  }
  // Each proposal holds a sentence of its own.
  expect(new Set(sentences).size).toBe(both.kinds.length);
  await expect(stateOf(pane)).toHaveText("Finding proposed");
  await expect(pane.locator("ul.inspection-findings")).toHaveCount(0);
  await expect(
    pane.getByRole("button", { name: "Mark as looked at", exact: true }),
  ).toHaveCount(0);
  await expectNoSidewaysScroll(page, WIDE, "a photograph with two proposals");
  await photograph(page, TWO_PROPOSED);

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=part 3, and criterion 15's last clause as a browser shows it: a manager approves a proposed finding of each new kind, weeds, mildew and the mailbox, each beside its picture, the kind's name, that kind's rule in the association's own words from `documents-2.jsonl` and the agent's sentence; each finding is then recorded as the manager's, under the manager's own label, with the proposal's own sentence, its photograph reads "Finding recorded", and it opens a violation of that kind for its own home, which needs a notice; and while a proposal waits the form that records a finding by hand offers the five other kinds and not its own;
// fails_when=for one of the three the row does not read "Finding proposed"; the pane lacks the picture decoded to 800 by 600 with its stored size and its alternative text, the agent's reading with the six kinds it was read against, or exactly one proposal with the kind, the rule's source and text, the sentence after the words that call it the agent's, "Proposed by Inspection agent" and Approve and Reject; the form behind Record a finding offers the kind whose proposal waits, or not the five others; an approval sends anything but one `approve_proposal`, or it is not carried out; the proposal stays; the photograph does not read "Finding recorded" with one finding, of the kind, with the proposal's sentence, "Recorded by" the manager's label and a link to its violation; a line still calls the sentence the agent's; the photograph still stands under "Not finished"; the violation is not that home's, of that kind, with that kind's rule, the one sighting of the round's day, the manager's, its picture, and "Needs a notice"; the violations that need a notice are not the one the earlier file left and these three, each first and last seen on the round's day; or the rounds' table does not then hold 3 photographs with a finding for the round;
// no_claim=Chromium only, at 1440 by 960; three proposals, each the first by its home's label of the photographs that hold one proposal, of its kind, and no other; the sentence is the stand-in's and is read from the page, once, to hold the finding to it. A rejection, a refused approval and a role that may not decide are the earlier file's, the page tests' and the server's. It passes once for a database: an approved proposal no longer waits.
test("a manager approves a proposed finding of each new kind beside its picture and its rule's text, and each opens a violation that needs a notice", async ({
  page,
}) => {
  const sent = watchSent(page);
  const round = upkeepRound();
  const { approved } = chooseUpkeepRows();
  const earlier = chooseReadingRows().approvedFinding;
  const manager = labelOf(managerEmail());
  const unfinished = notFinished().length;
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  let done = 0;
  for (const kind of UPKEEP_KINDS) {
    const home = approved[kind];
    const where = `the proposed finding of ${kind}`;

    // The photograph, from the round as it opens.
    await openRound(page, under, round.walkedOn);
    const rows = photographRows(page);
    await expect(rows, where).toHaveCount(unfinished - done);
    const row = await rowOfHome(page, home.label);
    await expect(row.locator(".inspection-row-state .pill"), where).toHaveText(
      "Finding proposed",
    );
    const pane = await openPhotograph(page, home);
    await expect(row, where).toHaveClass("chosen");
    const picture = pane.locator("img.inspection-picture");
    await expectDecoded(picture, where);
    await expect(picture, where).toHaveAttribute(
      "alt",
      pictureOf(home, round.walkedOn),
    );
    await expectDrawnInside(picture, pane, where);

    // What the agent made of it, and the one proposal: the kind, that
    // kind's rule, one sentence, who proposed it, and the two buttons.
    await expectReadAgainstTheSix(pane);
    const proposal = pane.locator(".inspection-proposal");
    const seen = await expectProposal(proposal, kind, under);
    await expect(stateOf(pane), where).toHaveText("Finding proposed");
    await expect(pane.locator("ul.inspection-findings"), where).toHaveCount(0);

    // While the proposal waits, the form that records a finding by hand
    // does not offer its kind, and offers the five others.
    const opener = pane.getByRole("button", {
      name: "Record a finding",
      exact: true,
    });
    const form = pane.locator("form.inspection-form");
    await opener.click();
    const field = form.getByRole("combobox", { name: "Kind", exact: true });
    await expect(field, where).toBeFocused();
    expect((await texts(field.locator("option"))).sort(), where).toEqual(
      [
        "Choose a kind",
        ...SIX_KINDS.filter((one) => one !== kind).map((one) => KIND_NAME[one]),
      ].sort(),
    );
    await form.getByRole("button", { name: "Cancel", exact: true }).click();
    await expect(form, where).toHaveCount(0);
    await expect(opener, where).toBeFocused();
    expect(sent, where).toEqual(Array.from({ length: done }, () => APPROVED));

    // Approve: one command, carried out, and the finding is the manager's.
    await proposal
      .getByRole("button", { name: "Approve", exact: true })
      .click();
    await expect(proposal, where).toHaveCount(0);
    done += 1;
    seenBefore.set(kind, seen);
    expect(sent, where).toEqual(Array.from({ length: done }, () => APPROVED));
    await expect(stateOf(pane), where).toHaveText("Finding recorded");
    const findings = pane.locator("ul.inspection-findings > li");
    await expect(findings, where).toHaveCount(1);
    await expect(
      findings.locator(".inspection-finding-kind"),
      where,
    ).toHaveText(KIND_NAME[kind]);
    await expect(
      findings.locator(".inspection-finding-seen"),
      where,
    ).toHaveText(seen);
    await expect(findings.locator(".inspection-finding-by"), where).toHaveText(
      `Recorded by ${manager}`,
    );
    // A finding a person recorded has no line that calls its sentence the
    // agent's, and what the agent read stays the agent's record.
    await expect(
      pane.getByText(AGENTS_OBSERVATION, { exact: true }),
      where,
    ).toHaveCount(0);
    await expect(readingOfPane(pane), where).toHaveText([SOMETHING_FOUND]);

    // It has left what is not finished.
    await expect(rows, where).toHaveCount(unfinished - done);
    expect(await texts(rows.locator("a.row-link")), where).not.toContain(
      home.label,
    );

    // The violation it opened: that home's, of that kind, under that
    // kind's rule, seen once, and without a notice.
    await findings
      .getByRole("link", { name: "Violation", exact: true })
      .click();
    await expect(page).toHaveURL(
      new RegExp(`${under}/inspections/violations/[0-9a-f-]{36}$`),
    );
    const violation = paneOf(page);
    await expect(
      violation.getByRole("heading", {
        name: `${KIND_NAME[kind]}, ${home.label}, ${home.street}`,
        exact: true,
        level: 2,
      }),
      where,
    ).toBeVisible();
    await expect(
      violation.locator(".inspection-violation-state .pill"),
      where,
    ).toHaveText("Needs a notice");
    await expectRuleText(violation, upkeepRuleOf(kind), under);
    const sightings = violation.locator("ol.inspection-sightings > li");
    await expect(sightings, where).toHaveCount(1);
    await expect(
      sightings.locator(".inspection-sighting-day"),
      where,
    ).toHaveText(dayInWords(round.walkedOn));
    await expect(
      sightings.locator(".inspection-sighting-observation"),
      where,
    ).toHaveText(seen);
    await expect(
      sightings.locator(".inspection-sighting-by"),
      where,
    ).toHaveText(`Recorded by ${manager}`);
    const latest = violation.locator(".inspection-violation-picture img");
    await expectDecoded(latest, `${where}, in its violation`);
    await expect(latest, where).toHaveAttribute(
      "alt",
      pictureOf(home, round.walkedOn),
    );
    await expect(main.getByRole("alert"), where).toHaveCount(0);
  }
  expect(done).toBe(3);

  // Three violations opened: with the one the earlier file left, four
  // need a notice, and each of the three is its own home's, first and
  // last seen on the round's day.
  await page.goto(`${under}/inspections/violations?status=to_notice`);
  const violations = main.locator("table.inspection-violations tbody tr");
  await expect(violations).toHaveCount(UPKEEP_KINDS.length + 1);
  await expect(violationRow(page, earlier.home, earlier.kind)).toHaveCount(1);
  for (const kind of UPKEEP_KINDS) {
    const row = violationRow(page, approved[kind], kind);
    await expect(row, kind).toHaveCount(1);
    await expect(row.locator("td").nth(2), kind).toHaveText(
      dayInWords(round.walkedOn),
    );
    await expect(row.locator("td").nth(3), kind).toHaveText(
      dayInWords(round.walkedOn),
    );
    // No notice yet: the cell of the notice is empty.
    await expect(row.locator("td").nth(4), kind).toHaveText("");
    await expect(row.locator("td").nth(5).locator(".pill"), kind).toHaveText(
      "Needs a notice",
    );
  }
  expect(new Set(UPKEEP_KINDS.map((kind) => approved[kind].key)).size).toBe(
    UPKEEP_KINDS.length,
  );

  // The rounds: the round now holds three photographs with a finding.
  const table = await openRounds(page, under);
  await expect
    .poll(async () => (await cellsOf(table))[0])
    .toEqual([
      dayInWords(round.walkedOn),
      String(round.photographs),
      String(UPKEEP_KINDS.length),
    ]);
  expect(sent).toEqual([APPROVED, APPROVED, APPROVED]);
});

// protects=part 4, and criterion 22 for a letter of a new kind: a manager opens the violation of mildew, reads the draft of its letter under the form's two days, makes the notice, and opens the letter, which is the draft, character by character, and the text the first piece's spec writes out for a first notice, from the world's own files, with the line "Notice 1 about mildew" and the section of the standards on outside walls; the violation then reads "Notice made";
// fails_when=the violations that need a notice are not four, or the violation of mildew does not open beside them in the address, with its kind and home as its heading, "Needs a notice", its rule's section, its one sighting with the sentence the proposal held, and the picture of that sighting decoded to 800 by 600; the form does not open with the keyboard's place in Notice date or offers Make notice before a draft is shown; the draft's paragraphs differ by a character from the letter written out here, whose fourth is "Notice 1 about mildew"; the page sends anything but one `make_violation_notice`, or it is not carried out; the form stays; the pane does not then hold "Notice 1" with its two days and the link to its letter, or still reads "Needs a notice"; the list under "Needs a notice" still holds the violation, or not the three others; the stored letter or the letter's page differs by a character from the draft; the letter's page lacks the notice's photograph decoded to 800 by 600 with its alternative text, or its button Print; the page is wider than the window; or the photograph of the letter cannot be written;
// no_claim=Chromium only, at 1440 by 960; one notice, the first of a violation with one sighting, of one new kind: the letters of weeds and of the mailbox are the server's tests and the page tests'; a second notice, a replaced section and `draft_changed` are the first piece's; the letter on paper is the first piece's browser test. It rests on the test before it, which read the sentence, and passes once for a database.
test("a manager makes a notice for the violation of mildew, and its letter is the draft, with the line Notice 1 about mildew", async ({
  page,
}) => {
  const sent = watchSent(page);
  const round = upkeepRound();
  const home = chooseUpkeepRows().approved.mildew;
  const rule = upkeepRuleOf("mildew");
  const manager = labelOf(managerEmail());
  const seen = seenBefore.get("mildew") ?? "";
  expect(seen, "the sentence the test before this one read").not.toBe("");
  const wanted = firstNotice("mildew", home, round.walkedOn, seen);
  const about = "Notice 1 about mildew";
  expect(wanted[3]).toBe(about);
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The violation of mildew, opened beside those that need a notice.
  await page.goto(`${under}/inspections/violations?status=to_notice`);
  const violations = main.locator("table.inspection-violations tbody tr");
  await expect(violations).toHaveCount(UPKEEP_KINDS.length + 1);
  const row = violationRow(page, home, "mildew");
  await row.getByRole("link", { name: home.label, exact: true }).click();
  await expect(page).toHaveURL(
    new RegExp(
      `${under}/inspections/violations/[0-9a-f-]{36}\\?status=to_notice$`,
    ),
  );
  const violationId =
    /\/violations\/([0-9a-f-]{36})\?/.exec(page.url())?.[1] ?? "";
  await expect(row).toHaveClass("chosen");
  const pane = paneOf(page);
  await expect(
    pane.getByRole("heading", {
      name: `${KIND_NAME.mildew}, ${home.label}, ${home.street}`,
      exact: true,
      level: 2,
    }),
  ).toBeVisible();
  const state = pane.locator(".inspection-violation-state .pill");
  await expect(state).toHaveText("Needs a notice");
  await expectRuleText(pane, rule, under);
  const sightings = pane.locator("ol.inspection-sightings > li");
  await expect(sightings).toHaveCount(1);
  await expect(sightings.locator(".inspection-sighting-day")).toHaveText(
    dayInWords(round.walkedOn),
  );
  await expect(
    sightings.locator(".inspection-sighting-observation"),
  ).toHaveText(seen);
  await expect(sightings.locator(".inspection-sighting-by")).toHaveText(
    `Recorded by ${manager}`,
  );
  const latest = pane.locator(".inspection-violation-picture img");
  await expectDecoded(latest, "the picture of the sighting");
  await expect(latest).toHaveAttribute("alt", pictureOf(home, round.walkedOn));
  await expect(pane.locator("ol.inspection-notices")).toHaveCount(0);

  // The form behind Make a notice: the keyboard's place is in its first
  // field, and nothing can be made while no draft is shown.
  const opener = pane.getByRole("button", {
    name: "Make a notice",
    exact: true,
  });
  const form = pane.locator("form.inspection-form");
  await opener.click();
  const noticeDate = form.getByLabel("Notice date", { exact: true });
  const make = form.getByRole("button", { name: "Make notice", exact: true });
  await expect(noticeDate).toBeFocused();
  await expect(make).toBeDisabled();
  await expect(form.locator(".inspection-letter-text")).toHaveCount(0);

  // With the two days the draft stands under the fields, and is the
  // letter written out here.
  await noticeDate.fill(NOTICE_DATE);
  await form.getByLabel("Put right by", { exact: true }).fill(CURE_BY);
  await expect.poll(() => paragraphsOf(form)).toEqual(wanted);
  const draft = await paragraphsOf(form);
  expect(draft[3]).toBe(about);
  await expect(make).toBeEnabled();
  await expectNoSidewaysScroll(page, WIDE, "the notice form with its draft");
  await make.click();

  // The form closes, the keyboard's place is on its button again, and the
  // violation holds its notice.
  await expect(form).toHaveCount(0);
  await expect(opener).toBeFocused();
  expect(sent).toEqual([NOTICE_MADE]);
  await expect(state).toHaveText("Notice made");
  const notices = pane.locator("ol.inspection-notices > li");
  await expect(notices).toHaveCount(1);
  await expect(notices.locator(".inspection-notice-line")).toHaveText(
    `Notice 1, dated ${dayInWords(NOTICE_DATE)}, to put right by ${dayInWords(CURE_BY)}`,
  );
  // It has left the list of those that need a notice; the three others
  // still stand there.
  await expect(violations).toHaveCount(UPKEEP_KINDS.length);
  await expect(row).toHaveCount(0);

  // The letter as it was stored: the draft, character by character.
  const stored = await ask<{ notices: { number: number; letter: string }[] }>(
    page,
    `/api/violations/${violationId}`,
  );
  expect(stored.notices.map((notice) => notice.number)).toEqual([1]);
  expect(stored.notices[0]?.letter).toBe(draft.join("\n\n"));
  expect(stored.notices[0]?.letter).toBe(wanted.join("\n\n"));

  // The letter's own page: the same paragraphs, with the line that says
  // what the notice is about, the notice's photograph under them, and
  // Print.
  await notices.getByRole("link", { name: "Open letter", exact: true }).click();
  await expect(page).toHaveURL(
    at(`${under}/inspections/violations/${violationId}/notices/1`),
  );
  await expect(marked(page)).toHaveText(["Violations"]);
  const letter = main.locator(".inspection-letter");
  await expect.poll(() => paragraphsOf(letter)).toEqual(draft);
  await expect(letter.locator(".inspection-letter-text p").nth(3)).toHaveText(
    about,
  );
  const evidence = letter.locator(".inspection-letter-picture img");
  await expectDecoded(evidence, "the photograph of the letter");
  await expect(evidence).toHaveAttribute(
    "alt",
    pictureOf(home, round.walkedOn),
  );
  await expectDrawnInside(evidence, letter, "the photograph in its letter");
  await expect(
    main.getByRole("button", { name: "Print", exact: true }),
  ).toBeVisible();
  await expectNoSidewaysScroll(page, WIDE, "a letter");
  await photograph(page, THE_NOTICE);
  expect(sent).toEqual([NOTICE_MADE]);
});

// protects=part 5: the Audit log names each of the four calls this file made by its phrase, with the command's name under it, as the manager's, carried out, for the association, and each entry's column What names the kind it is of by the kind's name on a page: Mildew for the notice, with the home and the notice's day, and Mailbox, Mildew and Weeds for the three approvals, each of which leaves two entries: the approval's, with the phrase of the command its proposal held, the kind, the home and the round's day, and before it the entry of that command as the approval carried it out, the finding recorded as the manager's, with the kind, the home and the round's day; the notice and each approval link to a violation, and the finding an approval recorded to its photograph in the round;
// fails_when=the log's seven newest entries are not the notice and then, for each of the three approvals, the last made first, the approval and the finding it recorded; a phrase is not "Made a violation notice", "Approved a proposal" or "Recorded a finding", or the name under it is not the command's as stored; an entry is not the manager's, not carried out or not the association's; the What of an approval is not "Record a finding", the kind's name, "Home" with the home's label and the round's day, joined by " · ", or names no kind; the What of a recorded finding is not the kind's name, the home and the round's day; the What of the notice is not the kind's name, the home and the notice's day; a kind's name does not stand in exactly the entries that are of it; an entry's What links nowhere, the notice's or an approval's elsewhere than to a violation of the association, or a recorded finding's elsewhere than to a photograph open in a round of it; or the eighth entry is one more approval, finding or notice of the manager's; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960; it reads what the page shows of the newest entries and takes no file of the log; a link is held by its address and is not followed. The entry of a finding that an approval carried out leads to the photograph and not to the violation, since no stored result is that entry's own: the test holds the page as it is. It rests on the two tests before it, and on no other call being made between them.
test("the Audit log names the three new kinds in the entries of the three approvals and of the notice", async ({
  page,
}) => {
  const sent = watchSent(page);
  const round = upkeepRound();
  const { approved } = chooseUpkeepRows();
  const name = association().name;
  const between = " · ";
  const homeOf = (kind: UpkeepKind) => `Home ${approved[kind].label}`;
  // The entries this file leaves, the newest first: the phrase of each,
  // its command's name as stored, what it names, and where its What
  // leads. An approval leaves two: its own, which leads to the violation
  // its stored result names, and before it the entry of the command it
  // carried out as the person who approved, whose own result is stored
  // with the approval and which leads to the photograph in its round.
  type Entry = [string, string, string, "violation" | "photograph"];
  const approval = (kind: UpkeepKind): Entry[] => [
    [
      "Approved a proposal",
      "approve_proposal",
      [
        "Record a finding",
        KIND_NAME[kind],
        homeOf(kind),
        dayInWords(round.walkedOn),
      ].join(between),
      "violation",
    ],
    [
      "Recorded a finding",
      "record_inspection_finding",
      [KIND_NAME[kind], homeOf(kind), dayInWords(round.walkedOn)].join(between),
      "photograph",
    ],
  ];
  const left: Entry[] = [
    [
      "Made a violation notice",
      "make_violation_notice",
      [KIND_NAME.mildew, homeOf("mildew"), dayInWords(NOTICE_DATE)].join(
        between,
      ),
      "violation",
    ],
    ...[...UPKEEP_KINDS].reverse().flatMap(approval),
  ];
  expect(left).toHaveLength(7);
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");
  const leadsTo = {
    violation: new RegExp(`^${under}/inspections/violations/[0-9a-f-]{36}$`),
    photograph: new RegExp(
      `^${under}/inspections/rounds/[0-9a-f-]{36}\\?photograph=[0-9a-f-]{36}$`,
    ),
  };

  await page.goto("/audit");
  await expect(heading(page, "Audit log")).toBeVisible();
  const entries = main.locator("table.audit tbody tr");
  await expect(entries).toHaveCount(50);
  for (const [place, [phrase, command, what, target]] of left.entries()) {
    const entry = entries.nth(place);
    const where = `entry ${place}, ${command}`;
    const cells = entry.getByRole("cell");
    await expect(cells.nth(1), where).toHaveText(actorCell(managerEmail()));
    await expect(entry.locator(".command-phrase"), where).toHaveText(phrase);
    await expect(entry.locator(".command-name"), where).toHaveText(command);
    await expect(cells.nth(3), where).toHaveText(what);
    await expect(cells.nth(3).getByRole("link"), where).toHaveAttribute(
      "href",
      leadsTo[target],
    );
    await expect(cells.nth(4), where).toHaveText("Done");
    await expect(cells.nth(5), where).toHaveText(name);
  }
  // The three kinds, by their names on a page, each in the What of the
  // entries that are of it: an approval and its finding, and for mildew
  // the notice as well.
  const whats = (await texts(entries.locator("td:nth-child(4)"))).slice(
    0,
    left.length,
  );
  for (const kind of UPKEEP_KINDS) {
    const naming = whats.filter((what) =>
      what.split(between).includes(KIND_NAME[kind]),
    );
    expect(naming, kind).toHaveLength(kind === "mildew" ? 3 : 2);
  }
  // The entry before the seven is none of this file's: no other call of
  // one of the three commands was made by the manager.
  const before = entries.nth(left.length);
  const byTheManager = actorCell(managerEmail()).test(
    ((await before.getByRole("cell").nth(1).textContent()) ?? "").trim(),
  );
  const earlier = (await before.locator(".command-name").textContent()) ?? "";
  expect(
    byTheManager && left.some(([, command]) => command === earlier),
    `the eighth entry, ${earlier}`,
  ).toBe(false);

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=part 6, and look rules 6 and 13 for what this piece adds: on a telephone a person can read the six kinds under Rules, record a line for a new kind from the standards with their long title, read the round and decide beside a photograph of the second drawing: at 390 by 844 nothing moves the page sideways on the Rules view, with its form open, on the round, or with the photograph that holds two proposed findings open, which stands before the list with its picture inside the window;
// fails_when=at 390 by 844 the document is wider than the window on the Rules view with its six cards, on that view with the form open and the standards chosen, on the round as it opens, or on the round with the photograph of two proposals open; the view does not draw six cards with six rules' texts; the round does not open on the photographs this file left unfinished; the open photograph's pane does not end above the list; its picture is not decoded or reaches past an edge of the window; or the page sends anything;
// no_claim=Chromium only; one size of window; a table wider than its card scrolls inside the card, which is not tried by hand here; no photograph is taken at this size. It sends nothing: the form is cancelled.
test("at 390 by 844 the Rules view with six kinds and the round of the second file move nothing sideways", async ({
  page,
}) => {
  const sent = watchSent(page);
  const round = upkeepRound();
  const { both } = chooseUpkeepRows();
  const waiting = upkeepLeftWaiting();
  const mailbox = upkeepRuleOf("mailbox");
  await page.setViewportSize(TELEPHONE);
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The rules: six cards, each with its rule's text.
  await page.goto(`${under}/inspections/rules`);
  await expect(main.getByRole("region")).toHaveCount(SIX_KINDS.length);
  await expect(main.locator(".inspection-rule-body")).toHaveCount(
    SIX_KINDS.length,
  );
  await expectNoSidewaysScroll(page, TELEPHONE, "the rules");
  // The form behind Record a rule, with a new kind and the long title of
  // the standards chosen. It is cancelled.
  await main
    .getByRole("button", { name: "Record a rule", exact: true })
    .click();
  const form = main.locator("form.inspection-form");
  await form
    .getByRole("combobox", { name: "Kind", exact: true })
    .selectOption({ label: KIND_NAME.mailbox });
  await form
    .getByRole("combobox", { name: "Document", exact: true })
    .selectOption({ label: mailbox.documentTitle });
  await expectNoSidewaysScroll(page, TELEPHONE, "the rules with the form open");
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);

  // The round as it opens: the photographs this file left unfinished.
  await openRound(page, under, round.walkedOn);
  const unfinished = new Set([
    ...waiting.needPerson.map((home) => home.key),
    ...waiting.findings.map((one) => one.home.key),
  ]);
  expect(unfinished.size).toBe(notFinished().length - UPKEEP_KINDS.length);
  await expect(photographRows(page)).toHaveCount(unfinished.size);
  await expectNoSidewaysScroll(page, TELEPHONE, "the round");

  // The photograph that holds two proposed findings, open: it stands
  // before the list, and its picture is wholly between the window's two
  // edges.
  const pane = await openPhotograph(page, both.home);
  await expect(pane.locator(".inspection-proposal")).toHaveCount(
    both.kinds.length,
  );
  const picture = pane.locator("img.inspection-picture");
  await expectDecoded(picture, "the photograph, small");
  const drawn = await picture.boundingBox();
  expect(drawn?.width ?? 0).toBeGreaterThan(0);
  expect(drawn?.x ?? -1).toBeGreaterThanOrEqual(0);
  expect((drawn?.x ?? 0) + (drawn?.width ?? 0)).toBeLessThanOrEqual(
    TELEPHONE.width,
  );
  const [open, list] = [
    await pane.boundingBox(),
    await main.locator(".inspection-list").boundingBox(),
  ];
  expect(open).not.toBeNull();
  expect((open?.y ?? 0) + (open?.height ?? 0)).toBeLessThanOrEqual(
    list?.y ?? 0,
  );
  await expectNoSidewaysScroll(page, TELEPHONE, "a photograph of the round");

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=a run leaves every photograph of the list, so that none the founder looks at is an older run's;
// fails_when=a photograph was not taken in this run, was taken out of order or twice, or its file is missing or empty;
// no_claim=what a photograph shows is not looked at: the look is judged by eye.
test("leaves the four photographs of the list in var/look", () => {
  expect(taken).toEqual(NAMES);
  for (const name of NAMES) {
    expect(statSync(`${LOOK_DIR}/${name}.png`).size, name).toBeGreaterThan(0);
  }
});

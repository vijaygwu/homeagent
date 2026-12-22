import { mkdirSync, rmSync, statSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  association,
  chooseReadingRows,
  dayInWords,
  fileCounts,
  type Home,
  leftWaiting,
  managerEmail,
  type RuleKind,
  type RuleOfFile,
  readingsLeft,
  rounds,
  ruleOf,
} from "../e2e/inspections-rows";
import { inPattern, labelOf } from "../e2e/zz-names-file";
import { associationPath } from "../e2e/zz-staff";

// What the agent that reads the photographs left, decided by a person in
// a real browser (docs/specs/m4-7-2-photograph-reading.md, "What `make
// check` and the demo run", and acceptance criteria 15, 16 and 22).
//
// It runs alone, by `playwright.inspections.config.ts`, after every file
// under `e2e/`, after the close desk's file, and after
// `scripts/check_photograph_readings.sh` has had the Inspection agent read
// the round of March of `assoc-001` with a stand-in for the model: 96
// readings, 5 proposals of a finding, 3 photographs that need a person,
// 88 with nothing found, and 5 proposals to close, none of them carried
// out. The files under `e2e/` never meet that world: they hold what waits
// and which runs there are.
//
// As the manager the world assigns that association, in the order the
// spec gives: the round as it opens, against those counts; what waits on
// Work, each thing by its own link; a proposed finding approved, which is
// then recorded under the manager's own label; one rejected, which leaves
// "Nothing found" with that label; a covered photograph marked as looked
// at; a proposed closing approved beside its two pictures, read side by
// side in a wide window and one under the other on a telephone; a second
// one refused, once a finding of its kind was recorded by hand on the
// photograph it names, and then rejected; and the agent's card and a run.
//
// Nothing of this can be taken back: a decision, a finding, a look and a
// closing are never changed or deleted. So, like the first piece's file,
// this one passes once for each database `make check` builds, and its
// tests rest on each other in the order they are written. Which rows it
// changes is `e2e/inspections-rows.ts`'s to say, from the world's files
// and from the rows the first piece's file changed; what a page should
// say is taken from those files and from the words the spec writes out,
// and never from the page, but for the sentence of a proposed finding,
// which is the stand-in's own and is read once, before it is approved, to
// hold the recorded finding to it. No name of the world is written here.
const WIDE = { width: 1440, height: 960 };
const TELEPHONE = { width: 390, height: 844 };

// A picture the world draws, as a browser decodes it.
const PICTURE = { width: 800, height: 600 };

const LOOK_DIR = "/repo/var/look";

// The four photographs this file writes, numbered after the others', in
// the order they are taken.
const ROUND_AS_READ = "102-round-as-read";
const PROPOSED_FINDING = "103-photograph-proposed-finding";
const PROPOSED_CLOSING = "104-violation-proposed-closing";
const AGENTS_CARD = "105-agents-inspection-card";
const NAMES = [ROUND_AS_READ, PROPOSED_FINDING, PROPOSED_CLOSING, AGENTS_CARD];

// The photographs this run has taken, by name.
const taken: string[] = [];

// The three kinds as stored, in the product's order, and their names on a
// page.
const KINDS: readonly RuleKind[] = ["lawn", "trash_containers", "vehicles"];
const KIND_NAME: Record<RuleKind, string> = {
  lawn: "Lawn",
  trash_containers: "Trash containers",
  vehicles: "Vehicles",
};

// The name the runner gives its agent, and the model that read: the
// stand-in.
const AGENT = "Inspection agent";
const MODEL = "stand-in";

// The words of a reading, as the spec writes them out ("Reading and the
// pages"), and the two reasons the seed's readings hold: the stand-in's
// for a covered picture ("The model call") and the system's for a number
// that is not the home's ("The answer and its check").
const READ_BY = "Read by the Inspection agent:";
const SOMETHING_FOUND = `${READ_BY} something found.`;
const NOTHING_FOUND = `${READ_BY} nothing found.`;
const HANDED_OVER = `${READ_BY} handed to a person.`;
const COVERED = "The yard and the driveway cannot be seen.";
const OTHER_NUMBER = "The number read in the picture is not this home's.";
// What stands before a proposed finding's sentence, on a line of its own.
const AGENTS_OBSERVATION = "The agent's observation:";

// The sentences of a proposed closing, of a refused approval and of the
// refusal `still_seen`, word for word.
const PROPOSED_FROM_READINGS =
  "The Inspection agent read the later photograph and found nothing of this kind. It proposes closing this as put right.";
const NO_LONGER = "This proposal can no longer be carried out. Reject it.";
const STILL_SEEN = "That photograph holds a finding of this kind.";

// What this file types: made-up sentences, written for it.
const NOTE_OF_THE_LOOK = "The picture is covered. Nothing is recorded from it.";
const SEEN_BY_HAND: Record<RuleKind, string> = {
  lawn: "Grass and weeds stand above the door's sill again.",
  trash_containers: "A container stands in view from the street again.",
  vehicles: "A vehicle that may not be kept here stands at the home again.",
};

// How many photographs a round's list asks for at a time.
const PAGE_OF_A_ROUND = 50;

// Every photograph is taken in the zone of Los Angeles, as the look's are
// (look rule 10): a pane shows the time a photograph was added.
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

/** The document is no wider than the window: nothing moves the page
 * sideways (look rule 6). */
async function expectNoSidewaysScroll(page: Page, where: string) {
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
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

/** A card of Work, by the heading of its kind. */
function cardOfWork(page: Page, headed: string): Locator {
  return page
    .getByRole("main")
    .locator("table.work")
    .filter({ has: page.locator("caption", { hasText: headed }) });
}

/** Everybody's work, drawn: at least one card is there, so that a card
 * that is missing is missing and not still loading. */
async function openWork(page: Page): Promise<void> {
  await page.goto("/work?scope=all");
  await expect(heading(page, "Work")).toBeVisible();
  await expect(
    page.getByRole("main").locator("table.work").first(),
  ).toBeVisible();
}

/** What a proposed finding is called on Work: the command's phrase and
 * the words of its thing, the kind, the home and the round's day. */
function findingOnWork(
  one: { home: Home; kind: RuleKind },
  day: string,
): string {
  return [
    "Record a finding",
    KIND_NAME[one.kind],
    `Home ${one.home.label}`,
    dayInWords(day),
  ].join(" · ");
}

/** What a proposed closing is called on Work: the command's phrase, and
 * the kind and the home of its violation. */
function closingOnWork(one: { home: Home; kind: RuleKind }): string {
  return [
    "Close a violation",
    KIND_NAME[one.kind],
    `Home ${one.home.label}`,
  ].join(" · ");
}

/** A round, opened from the list of the rounds by its day. */
async function openRound(page: Page, under: string, day: string) {
  await page.goto(`${under}/inspections`);
  await expect(heading(page, "Inspections")).toBeVisible();
  const table = page
    .getByRole("main")
    .getByRole("table", { name: "Rounds", exact: true });
  await table.getByRole("link", { name: dayInWords(day), exact: true }).click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/inspections/rounds/[0-9a-f-]{36}$`),
  );
  await expect(heading(page, `Round of ${dayInWords(day)}`, 2)).toBeVisible();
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

/** Every row of a round's list under its filter: more of the list is
 * loaded while there is more. */
async function loadAll(page: Page): Promise<void> {
  const rows = photographRows(page);
  const more = page
    .getByRole("main")
    .getByRole("button", { name: "Load more", exact: true });
  await expect(rows.first()).toBeVisible();
  while ((await more.count()) > 0) {
    const before = await rows.count();
    await more.click();
    await expect.poll(() => rows.count()).toBeGreaterThan(before);
  }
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

/** The row of the violations' list for a home and a kind. */
function violationRow(
  page: Page,
  home: { label: string },
  kind: RuleKind,
): Locator {
  return page
    .getByRole("main")
    .locator("table.inspection-violations tbody tr")
    .filter({ has: page.getByRole("link", { name: home.label, exact: true }) })
    .filter({
      has: page.getByRole("cell", { name: KIND_NAME[kind], exact: true }),
    });
}

/** A violation, opened beside the list of those that are not closed by
 * its home's label. Returns its pane. */
async function openViolation(
  page: Page,
  under: string,
  one: { home: Home; kind: RuleKind },
): Promise<Locator> {
  await page.goto(`${under}/inspections/violations`);
  const row = violationRow(page, one.home, one.kind);
  await expect(row).toHaveCount(1);
  await row.getByRole("link", { name: one.home.label, exact: true }).click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/inspections/violations/[0-9a-f-]{36}$`),
  );
  const pane = paneOf(page);
  await expect(
    pane.getByRole("heading", {
      name: `${KIND_NAME[one.kind]}, ${one.home.label}, ${one.home.street}`,
      exact: true,
      level: 2,
    }),
  ).toBeVisible();
  return pane;
}

/** The rule of a kind as a pane shows it: its source on one line, and
 * under it the section's own text. */
async function expectRuleText(
  within: Locator,
  rule: RuleOfFile,
): Promise<void> {
  const text = within.locator(".inspection-rule-text");
  await expect(text.locator(".inspection-rule-source")).toHaveText(
    `${rule.documentTitle}, section ${rule.number}, ${rule.heading}`,
  );
  await expect(text.locator(".inspection-rule-body")).toHaveText(rule.body);
}

/** Photograph the whole page into var/look/ under `name`, over what is
 * there, once the header of the association and the three counts beside
 * the side links have arrived, so that a run's pictures are a run's. */
async function photograph(page: Page, name: string): Promise<void> {
  await expect(
    page
      .getByRole("region", { name: "Association in view", exact: true })
      .getByRole("heading", { name: association().name, exact: true }),
  ).toBeVisible();
  await photographPage(page, name);
}

/** The same for a page that is of no association. */
async function photographPage(page: Page, name: string): Promise<void> {
  await expect(
    page
      .getByRole("navigation", { name: "Main", exact: true })
      .locator(".place-count"),
  ).toHaveCount(3);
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
 * left it, by label: those that need a person and those with a finding
 * proposed, each with the words of its state and of its reading. */
function notFinished(): { home: Home; state: string; reading: string[] }[] {
  const left = readingsLeft();
  const rows = [
    ...left.covered.map((home) => ({
      home,
      state: "Needs a person",
      reading: [HANDED_OVER, COVERED],
    })),
    ...left.otherNumber.map(({ home, shown }) => ({
      home,
      state: "Needs a person",
      reading: [HANDED_OVER, OTHER_NUMBER, `Number read: ${shown}`],
    })),
    // A photograph with several findings proposed is one row.
    ...left.findings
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

// protects=the first part of the piece's browser file: a manager reads the round of March as the agent's reading left it, against the counts the spec states and the world's files give: the round opens on what is not finished, the photographs that need a person and those with a finding proposed, each with the words of its state and of the agent's reading, and every state stands under its own choice of the filter;
// fails_when=the helper's reading of the world's files does not come to 96 photographs read, 4 passed over, 5 findings proposed on 5 photographs, 3 of them on a condition that is still there and 2 new, 2 covered pictures and 1 with another home's number, 88 with nothing found and 5 closings proposed; the rounds' table does not hold March with 100 photographs and 4 with a finding; the round does not open on "Not finished"; its rows are not those eight homes in the order of their labels, each with its street, its state's words and the reading's words, with the reason of a covered picture, or of a number that is not the home's and the digits that were read; a caution stands above the list though every reading was held against the rules that stand; "Needs a person" does not hold the three, "Finding proposed" the five, "Not read" none, "Nothing found" the 88, each read by the agent with nothing found, "Finding recorded" the four that were passed over, with no reading, or "All" the hundred; the choice is not kept in the address; the page is wider than the window; the photograph of the round cannot be written; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960; `assoc-001` of seed 1, one round, read by a stand-in that is no model; what the list shows of a reading held against a rule line that changed since is the page tests'. It sends nothing, and reads the same until the next test decides something.
test("a manager reads the round of March as the agent's reading left it: what is not finished first, and each state under its own choice", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [, march] = rounds();
  const left = readingsLeft();
  const fresh = left.findings.filter((finding) => finding.open === null);
  const still = left.findings.filter((finding) => finding.open !== null);
  // What the spec says the agent leaves on the rows as the first piece's
  // browser file left them, written out.
  expect(left.walkedOn).toBe(march.walkedOn);
  expect(left.photographs).toBe(100);
  expect(left.passedOver).toHaveLength(4);
  expect(left.photographs - left.passedOver.length).toBe(96);
  expect(left.findings).toHaveLength(5);
  expect([still.length, fresh.length]).toEqual([3, 2]);
  expect(new Set(left.findings.map((one) => one.home.key)).size).toBe(5);
  expect([left.covered.length, left.otherNumber.length]).toEqual([2, 1]);
  expect(left.nothingFound).toHaveLength(88);
  expect(left.closings).toHaveLength(5);
  const expected = notFinished();
  expect(expected).toHaveLength(8);

  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The rounds: March holds its hundred photographs, and the four with a
  // finding that the agent passed over.
  await page.goto(`${under}/inspections`);
  await expect(heading(page, "Inspections")).toBeVisible();
  const table = main.getByRole("table", { name: "Rounds", exact: true });
  await expect
    .poll(() => cellsOf(table))
    .toContainEqual([
      dayInWords(march.walkedOn),
      String(left.photographs),
      String(left.passedOver.length),
    ]);

  // The round opens on what is not finished: the photographs that need a
  // person and those with a finding proposed, by their homes' labels.
  await table
    .getByRole("link", { name: dayInWords(march.walkedOn), exact: true })
    .click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/inspections/rounds/[0-9a-f-]{36}$`),
  );
  const round = new URL(page.url()).pathname;
  await expect(
    heading(page, `Round of ${dayInWords(march.walkedOn)}`, 2),
  ).toBeVisible();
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
  // Every reading was held against the rule lines that stand: the round
  // says nothing above its list.
  await expect(main.locator(".inspection-round-caution")).toHaveCount(0);
  await expectNoSidewaysScroll(page, "the round as it opens");
  await photograph(page, ROUND_AS_READ);

  // Each state under its own choice, which the address keeps.
  await underShow(page, "Needs a person");
  await expect(page).toHaveURL(at(`${round}?state=needs_person`));
  const needPerson = expected.filter((one) => one.state === "Needs a person");
  await expect(rows).toHaveCount(needPerson.length);
  expect(await texts(rows.locator("a.row-link"))).toEqual(
    needPerson.map((one) => one.home.label),
  );

  await underShow(page, "Finding proposed");
  await expect(page).toHaveURL(at(`${round}?state=finding_proposed`));
  const proposed = expected.filter((one) => one.state === "Finding proposed");
  await expect(rows).toHaveCount(proposed.length);
  expect(await texts(rows.locator("a.row-link"))).toEqual(
    proposed.map((one) => one.home.label),
  );

  // Nothing is left unread: the agent read every photograph it could.
  await underShow(page, "Not read");
  await expect(page).toHaveURL(at(`${round}?state=not_read`));
  await expect(main.getByText("No photograph to show.")).toBeVisible();
  await expect(rows).toHaveCount(0);

  // Nothing found: fifty at a time, and each is the agent's reading, said
  // as the agent's.
  await underShow(page, "Nothing found");
  await expect(page).toHaveURL(at(`${round}?state=nothing_found`));
  await expect(rows).toHaveCount(PAGE_OF_A_ROUND);
  await loadAll(page);
  await expect(rows).toHaveCount(left.nothingFound.length);
  expect(await texts(rows.locator("a.row-link"))).toEqual(
    labels(left.nothingFound),
  );
  expect(await texts(rows.locator(".inspection-row-state .pill"))).toEqual(
    left.nothingFound.map(() => "Nothing found"),
  );
  expect(await texts(rows.locator(".inspection-row-reading"))).toEqual(
    left.nothingFound.map(() => NOTHING_FOUND),
  );

  // Finding recorded: the four the agent passed over, which it did not
  // read.
  await underShow(page, "Finding recorded");
  await expect(page).toHaveURL(at(`${round}?state=finding_recorded`));
  await expect(rows).toHaveCount(left.passedOver.length);
  expect(await texts(rows.locator("a.row-link"))).toEqual(
    labels(left.passedOver),
  );
  await expect(rows.locator(".inspection-row-reading")).toHaveCount(0);

  await underShow(page, "All");
  await expect(page).toHaveURL(at(`${round}?state=all`));
  await loadAll(page);
  await expect(rows).toHaveCount(left.photographs);

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=criterion 22 of the piece: on Work a proposed finding leads to its photograph open in its round and a proposed closing to its violation, each by the item's own link; and the photographs of the round that need a person stand as one line that carries the round's day and leads to the round under that filter;
// fails_when=the card of proposals does not hold exactly the ten the agent left, each called by its command's phrase and its thing, the kind, the home and for a finding the round's day, and each proposed by the Inspection agent for the association; the link of a proposed finding is not the address of its round with a photograph, or does not open that home's photograph beside the list with the finding proposed on it; the link of a proposed closing is not the address of a violation, or does not open that home's violation of that kind with its proposed closing; the card of photographs does not count three, in one line "3 photographs need a person, round of" and March's day, for the association, or that line does not lead to the round under `state=needs_person` with the three homes; a violation waits for a notice before anything is decided; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960, on everybody's work; the order of the proposals in their card is not held; the count beside the side link Work is not read. It sends nothing.
test("on Work a proposed finding leads to its photograph, a proposed closing to its violation, and the line of photographs that need a person to the round under that filter", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [, march] = rounds();
  const left = readingsLeft();
  const chosen = chooseReadingRows();
  const name = association().name;
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The proposals to decide: the five findings and the five closings.
  await openWork(page);
  const proposals = cardOfWork(page, "Proposals to decide");
  await expect(proposals).toHaveCount(1);
  const waiting = [
    ...left.findings.map((one) => findingOnWork(one, march.walkedOn)),
    ...left.closings.map((one) => closingOnWork(one)),
  ];
  await expect(proposals.locator("caption")).toHaveText(
    new RegExp(`^Proposals to decide\\s*${waiting.length}$`),
  );
  expect(waiting).toHaveLength(10);
  expect(new Set(waiting).size).toBe(waiting.length);
  const items = proposals.locator("tbody tr");
  await expect(items).toHaveCount(waiting.length);
  expect((await texts(items.locator("a.row-link"))).sort()).toEqual(
    [...waiting].sort(),
  );
  expect(await texts(items.locator("td:nth-child(2)"))).toEqual(
    waiting.map(() => `Proposed by ${AGENT}`),
  );
  expect(await texts(items.locator("td:nth-child(4)"))).toEqual(
    waiting.map(() => name),
  );
  // Nothing waits for a notice yet.
  await expect(cardOfWork(page, "Violations that need a notice")).toHaveCount(
    0,
  );

  // A proposed finding: its link is its photograph, open in its round.
  const finding = chosen.approvedFinding;
  const toPhotograph = proposals.getByRole("link", {
    name: findingOnWork(finding, march.walkedOn),
    exact: true,
  });
  await expect(toPhotograph).toHaveAttribute(
    "href",
    new RegExp(
      `^${under}/inspections/rounds/[0-9a-f-]{36}\\?photograph=[0-9a-f-]{36}$`,
    ),
  );
  await toPhotograph.click();
  await expect(page).toHaveURL(
    new RegExp(
      `${under}/inspections/rounds/[0-9a-f-]{36}\\?photograph=[0-9a-f-]{36}$`,
    ),
  );
  await expect(
    heading(page, `Round of ${dayInWords(march.walkedOn)}`, 2),
  ).toBeVisible();
  const photographPane = paneOf(page);
  await expect(
    photographPane.getByRole("heading", {
      name: `${finding.home.label}, ${finding.home.street}`,
      exact: true,
      level: 3,
    }),
  ).toBeVisible();
  await expect(
    photographPane.locator(".inspection-proposal .inspection-finding-kind"),
  ).toHaveText([KIND_NAME[finding.kind]]);
  await expect(main.locator("tr.chosen a.row-link")).toHaveText([
    finding.home.label,
  ]);

  // A proposed closing: its link is its violation, open beside the list.
  await openWork(page);
  const closing = chosen.approvedClosing;
  const toViolation = proposals.getByRole("link", {
    name: closingOnWork(closing),
    exact: true,
  });
  await expect(toViolation).toHaveAttribute(
    "href",
    new RegExp(`^${under}/inspections/violations/[0-9a-f-]{36}$`),
  );
  await toViolation.click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/inspections/violations/[0-9a-f-]{36}$`),
  );
  const violationPane = paneOf(page);
  await expect(
    violationPane.getByRole("heading", {
      name: `${KIND_NAME[closing.kind]}, ${closing.home.label}, ${closing.home.street}`,
      exact: true,
      level: 2,
    }),
  ).toBeVisible();
  await expect(
    violationPane.locator(".inspection-proposed-closing"),
  ).toHaveCount(1);

  // The photographs that need a person: one line for the round, with its
  // day, which leads to the round under that filter.
  await openWork(page);
  const needPerson = [
    ...left.covered,
    ...left.otherNumber.map((one) => one.home),
  ].sort((one, other) => (one.label < other.label ? -1 : 1));
  expect(needPerson).toHaveLength(3);
  const card = cardOfWork(page, "Photographs that need a person");
  await expect(card).toHaveCount(1);
  await expect(card.locator("caption")).toHaveText(
    new RegExp(`^Photographs that need a person\\s*${needPerson.length}$`),
  );
  await expect(card.locator("tbody tr")).toHaveCount(1);
  const line = card.getByRole("link", {
    name: `${needPerson.length} photographs need a person, round of ${dayInWords(march.walkedOn)}`,
    exact: true,
  });
  await expect(line).toHaveCount(1);
  await expect(card.locator("tbody tr td").last()).toHaveText(name);
  await line.click();
  await expect(page).toHaveURL(
    new RegExp(
      `${under}/inspections/rounds/[0-9a-f-]{36}\\?state=needs_person$`,
    ),
  );
  await expect(
    heading(page, `Round of ${dayInWords(march.walkedOn)}`, 2),
  ).toBeVisible();
  await expect(showOf(page).locator("option:checked")).toHaveText(
    "Needs a person",
  );
  const rows = photographRows(page);
  await expect(rows).toHaveCount(needPerson.length);
  expect(await texts(rows.locator("a.row-link"))).toEqual(labels(needPerson));

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=criterion 15, its first part: a manager opens a photograph on which the agent proposed a finding on a new condition, reads beside the picture that the agent read it, with which model and against which rule lines, the kind, that kind's rule in the association's own words and the one sentence of what is seen, cannot record that kind by hand while its proposal waits, and approves: the finding is recorded as the manager's, under the manager's own label, the photograph reads "Finding recorded", and the finding opens a violation that needs a notice;
// fails_when=the row does not read "Finding proposed"; the pane lacks the picture decoded to 800 by 600, "Read by the Inspection agent: something found.", the stand-in's name, "Read against:" with the three kinds and their sections' numbers from the world's file, or says that a rule has changed since; the proposal does not show the kind, the rule's source and text, a sentence of at most 300 characters, "Proposed by Inspection agent" and the buttons Approve and Reject, in that order; the photograph offers Mark as looked at; the form behind Record a finding offers the kind whose proposal waits, or not the two others; the photograph of the pane cannot be written; the approval sends anything but one `approve_proposal`, or it is not carried out; the proposal stays; the photograph does not read "Finding recorded" with one finding, of the kind, with the proposal's own sentence, "Recorded by" the manager's label and a link to its violation; the agent's reading is no longer shown as the agent's; the photograph still stands under "Not finished", or not under "Finding recorded"; or the violation is not that home's, of that kind, with the one sighting of March, the manager's, and "Needs a notice";
// no_claim=Chromium only, at 1440 by 960; one proposal, the first by its home's label of those on a new condition. The sentence is the stand-in's and is read from the page, once, to hold the finding to it. A proposal whose approval is refused is this file's sixth test's; a role that may not decide is the page tests' and the server's.
test("a manager approves a proposed finding beside its picture, and it is recorded under the manager's own label", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [, march] = rounds();
  const { home, kind } = chooseReadingRows().approvedFinding;
  const rule = ruleOf(kind);
  const manager = labelOf(managerEmail());
  const unfinished = notFinished().length;
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The photograph, from the round as it opens.
  await openRound(page, under, march.walkedOn);
  const rows = photographRows(page);
  await expect(rows).toHaveCount(unfinished);
  const row = await rowOfHome(page, home.label);
  await expect(row.locator(".inspection-row-state .pill")).toHaveText(
    "Finding proposed",
  );
  const pane = await openPhotograph(page, home);
  await expect(row).toHaveClass("chosen");
  const picture = pane.locator("img.inspection-picture");
  await expectDecoded(picture, "the photograph with a proposed finding");
  await expect(picture).toHaveAttribute("alt", pictureOf(home, march.walkedOn));
  await expectDrawnInside(picture, pane, "the photograph in its pane");

  // What the agent made of it, and what it was read against.
  const reading = pane.locator(".inspection-reading");
  await expect(readingOfPane(pane)).toHaveText([SOMETHING_FOUND]);
  await expect(reading.locator(".inspection-reading-model")).toHaveText(MODEL);
  await expect(reading.locator(".inspection-reading-against")).toHaveText(
    "Read against:",
  );
  await expect(reading.locator("li.inspection-reading-rule")).toHaveText(
    KINDS.map((one) => `${KIND_NAME[one]}, section ${ruleOf(one).number}`),
  );
  await expect(pane.locator(".inspection-reading-changed")).toHaveCount(0);

  // The proposal: the kind, that kind's rule, one sentence, who proposed
  // it, and the two buttons.
  const proposal = pane.locator(".inspection-proposal");
  await expect(proposal).toHaveCount(1);
  await expect(proposal.locator(".inspection-finding-kind")).toHaveText(
    KIND_NAME[kind],
  );
  await expectRuleText(proposal, rule);
  // The words that say whose sentence follows the rule's own text, on a
  // line of their own, directly before the sentence.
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
  expect(seen.length).toBeGreaterThan(0);
  expect(seen.length).toBeLessThanOrEqual(300);
  await expect(proposal.locator(".inspection-finding-by")).toHaveText(
    `Proposed by ${AGENT}`,
  );
  await expect(proposal.getByRole("button")).toHaveText(["Approve", "Reject"]);
  await expect(stateOf(pane)).toHaveText("Finding proposed");
  await expect(pane.locator("ul.inspection-findings")).toHaveCount(0);
  await expect(
    pane.getByRole("button", { name: "Mark as looked at", exact: true }),
  ).toHaveCount(0);
  await expectNoSidewaysScroll(page, "a photograph with a proposed finding");
  await photograph(page, PROPOSED_FINDING);

  // While the proposal waits, the form that records a finding by hand
  // does not offer its kind, and offers the two others.
  const opener = pane.getByRole("button", {
    name: "Record a finding",
    exact: true,
  });
  const form = pane.locator("form.inspection-form");
  await opener.click();
  const field = form.getByRole("combobox", { name: "Kind", exact: true });
  await expect(field).toBeFocused();
  expect((await texts(field.locator("option"))).sort()).toEqual(
    [
      "Choose a kind",
      ...KINDS.filter((one) => one !== kind).map((one) => KIND_NAME[one]),
    ].sort(),
  );
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(opener).toBeFocused();
  expect(sent).toEqual([]);

  // Approve: one command, carried out, and the finding is the manager's.
  await proposal.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(proposal).toHaveCount(0);
  expect(sent).toEqual(["POST /api/commands/approve_proposal 200"]);
  await expect(stateOf(pane)).toHaveText("Finding recorded");
  const findings = pane.locator("ul.inspection-findings > li");
  await expect(findings).toHaveCount(1);
  await expect(findings.locator(".inspection-finding-kind")).toHaveText(
    KIND_NAME[kind],
  );
  await expect(findings.locator(".inspection-finding-seen")).toHaveText(seen);
  await expect(findings.locator(".inspection-finding-by")).toHaveText(
    `Recorded by ${manager}`,
  );
  // A finding a person recorded has no line that calls its sentence the
  // agent's.
  await expect(pane.getByText(AGENTS_OBSERVATION, { exact: true })).toHaveCount(
    0,
  );
  // What the agent read stays the agent's record.
  await expect(readingOfPane(pane)).toHaveText([SOMETHING_FOUND]);
  await expect(pane.locator(".inspection-photograph-said")).toHaveCount(0);

  // It has left what is not finished, and stands under Finding recorded.
  await expect(rows).toHaveCount(unfinished - 1);
  expect(await texts(rows.locator("a.row-link"))).not.toContain(home.label);
  await underShow(page, "Finding recorded");
  const recorded = await rowOfHome(page, home.label);
  await expect(recorded).toHaveClass("chosen");
  await expect(recorded.locator(".inspection-finding-kind")).toHaveText(
    KIND_NAME[kind],
  );
  await expect(recorded.locator(".inspection-finding-seen")).toHaveText(seen);

  // The violation it opened: that home's, of that kind, seen once, and
  // without a notice.
  await findings.getByRole("link", { name: "Violation", exact: true }).click();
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
  ).toBeVisible();
  await expect(
    violation.locator(".inspection-violation-state .pill"),
  ).toHaveText("Needs a notice");
  const sightings = violation.locator("ol.inspection-sightings > li");
  await expect(sightings).toHaveCount(1);
  await expect(sightings.locator(".inspection-sighting-day")).toHaveText(
    dayInWords(march.walkedOn),
  );
  await expect(
    sightings.locator(".inspection-sighting-observation"),
  ).toHaveText(seen);
  await expect(sightings.locator(".inspection-sighting-by")).toHaveText(
    `Recorded by ${manager}`,
  );
  await expect(main.getByRole("alert")).toHaveCount(0);
  expect(sent).toEqual(["POST /api/commands/approve_proposal 200"]);
});

// protects=criterion 15, its second part: a manager rejects the one finding the agent proposed on a photograph, and the photograph then reads "Nothing found" with the manager's label as the person who rejected it; the agent's reading is still shown as the agent's and nowhere as a person's look; and the home's violation is as it was;
// fails_when=the row does not read "Finding proposed" or the pane does not show the one proposal of the kind; the rejection sends anything but one `reject_proposal`, or it is not carried out; the proposal stays; the photograph does not read "Nothing found" with "A proposed finding was rejected by" and the manager's label, shows a finding, or says that a person looked at it; the agent's reading no longer reads "something found."; the photograph still stands under "Not finished", or does not stand under "Nothing found"; or the home's violation of the kind is not open with the one sighting of February;
// no_claim=Chromium only, at 1440 by 960; one proposal, the first by its home's label of those on a condition that is still there. That a rejected proposal keeps a closing from being proposed from that photograph is the server's test.
test("a manager rejects a proposed finding, and the photograph reads Nothing found with the manager's label", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [february, march] = rounds();
  const { home, kind, open } = chooseReadingRows().rejectedFinding;
  const manager = labelOf(managerEmail());
  await signIn(page, managerEmail());
  const under = await associationPath(page);

  await openRound(page, under, march.walkedOn);
  const rows = photographRows(page);
  await expect(rows.first()).toBeVisible();
  const before = await rows.count();
  const row = await rowOfHome(page, home.label);
  await expect(row.locator(".inspection-row-state .pill")).toHaveText(
    "Finding proposed",
  );
  const pane = await openPhotograph(page, home);
  await expectDecoded(
    pane.locator("img.inspection-picture"),
    "the photograph whose proposal is rejected",
  );
  const proposal = pane.locator(".inspection-proposal");
  await expect(proposal).toHaveCount(1);
  await expect(proposal.locator(".inspection-finding-kind")).toHaveText(
    KIND_NAME[kind],
  );
  await expect(stateOf(pane)).toHaveText("Finding proposed");

  // Reject: one command, carried out.
  await proposal.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(proposal).toHaveCount(0);
  expect(sent).toEqual(["POST /api/commands/reject_proposal 200"]);
  await expect(stateOf(pane)).toHaveText("Nothing found");
  await expect(pane.locator(".inspection-photograph-said")).toHaveText([
    `A proposed finding was rejected by ${manager}`,
  ]);
  await expect(pane.locator("ul.inspection-findings")).toHaveCount(0);
  // The agent's record is as it was, and no look is shown.
  await expect(readingOfPane(pane)).toHaveText([SOMETHING_FOUND]);
  await expect(pane.locator(".inspection-look-note")).toHaveCount(0);
  await expect(
    pane.getByRole("button", { name: "Mark as looked at", exact: true }),
  ).toHaveCount(0);

  // It has left what is not finished, and stands under Nothing found.
  await expect(rows).toHaveCount(before - 1);
  expect(await texts(rows.locator("a.row-link"))).not.toContain(home.label);
  await underShow(page, "Nothing found");
  const found = await rowOfHome(page, home.label);
  await expect(found).toHaveClass("chosen");
  await expect(found.locator(".inspection-row-state .pill")).toHaveText(
    "Nothing found",
  );

  // The home's violation of that kind is as it was: open, seen once.
  expect(open.firstSeen).toBe(february.walkedOn);
  const violation = await openViolation(page, under, { home, kind });
  const sightings = violation.locator("ol.inspection-sightings > li");
  await expect(sightings).toHaveCount(1);
  await expect(sightings.locator(".inspection-sighting-day")).toHaveText(
    dayInWords(february.walkedOn),
  );
  await expect(
    sightings.locator(".inspection-sighting-observation"),
  ).toHaveText(open.observation);
  expect(sent).toEqual(["POST /api/commands/reject_proposal 200"]);
});

// protects=a manager marks a covered photograph, which the agent handed to a person, as looked at, with a note: the photograph then reads "Nothing found" with "Looked at by" and the manager's label and the note, and the agent's reading is still shown as the agent's, with the reason it gave;
// fails_when=the row does not read "Needs a person" with the agent's reading and the reason of a covered picture; the pane does not show that reading, or shows a proposal; the form behind Mark as looked at does not open with the keyboard's place in Note, close on Cancel and return the place to its button; marking sends anything but one `record_photograph_looked_at`, or it is not carried out; the form stays; the photograph does not read "Nothing found" with "Looked at by" and the manager's label and the note under it; the button is still offered; the agent's reading is gone or reads as a person's; or the photograph still stands under "Not finished";
// no_claim=Chromium only, at 1440 by 960; one photograph, the first covered one by its home's label; the refusals of the command are the server's and the page tests'.
test("a manager marks a covered photograph as looked at, and it reads Nothing found with the manager's label and note", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [, march] = rounds();
  const home = chooseReadingRows().lookedAt;
  const manager = labelOf(managerEmail());
  await signIn(page, managerEmail());
  const under = await associationPath(page);

  await openRound(page, under, march.walkedOn);
  const rows = photographRows(page);
  await expect(rows.first()).toBeVisible();
  const before = await rows.count();
  const row = await rowOfHome(page, home.label);
  await expect(row.locator(".inspection-row-state .pill")).toHaveText(
    "Needs a person",
  );
  await expect(readingOfRow(row)).toHaveText([HANDED_OVER, COVERED]);
  const pane = await openPhotograph(page, home);
  await expectDecoded(
    pane.locator("img.inspection-picture"),
    "the covered photograph",
  );
  await expect(readingOfPane(pane)).toHaveText([HANDED_OVER, COVERED]);
  await expect(pane.locator(".inspection-proposal")).toHaveCount(0);
  await expect(stateOf(pane)).toHaveText("Needs a person");

  // The form behind Mark as looked at: the keyboard's place is in its
  // one field, and Cancel closes it and returns the place to the button.
  const opener = pane.getByRole("button", {
    name: "Mark as looked at",
    exact: true,
  });
  const form = pane.locator("form.inspection-form");
  await opener.click();
  const note = form.getByRole("textbox", { name: "Note", exact: true });
  await expect(note).toBeFocused();
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(opener).toBeFocused();
  expect(sent).toEqual([]);

  // Open again, with a note: one command, carried out.
  await opener.click();
  await expect(note).toBeFocused();
  await note.fill(NOTE_OF_THE_LOOK);
  await form.getByRole("button", { name: "Mark", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(stateOf(pane)).toHaveText("Nothing found");
  expect(sent).toEqual(["POST /api/commands/record_photograph_looked_at 200"]);
  await expect(pane.locator(".inspection-photograph-said")).toHaveText([
    `Looked at by ${manager}`,
  ]);
  await expect(pane.locator(".inspection-look-note")).toHaveText(
    NOTE_OF_THE_LOOK,
  );
  await expect(opener).toHaveCount(0);
  // The agent's record is as it was.
  await expect(readingOfPane(pane)).toHaveText([HANDED_OVER, COVERED]);

  // It has left what is not finished.
  await expect(rows).toHaveCount(before - 1);
  expect(await texts(rows.locator("a.row-link"))).not.toContain(home.label);
  expect(sent).toEqual(["POST /api/commands/record_photograph_looked_at 200"]);
});

// protects=criterion 15, its last part: a manager opens a violation the agent proposes to close, reads that the proposal rests on the agent's reading, and sees the picture of the last sighting and the later one under "Last seen" and "Later": side by side in a window of 1440 by 960, and one under the other, with a document no wider than the window, at 390 by 844; while the proposal waits the closing form does not offer "Put right"; and approving closes the violation as put right, as the manager's, with the photograph the proposal named;
// fails_when=the pane lacks the heading "Proposed closing", the sentence of the agent's reading, the two captions, February's picture first and March's second, each decoded to 800 by 600 and inside the pane, or Approve and Reject; at 1440 by 960 the two do not begin at one height with the first ending before the second begins; at 390 by 844 the second does not begin under the end of the first at the same left edge, a picture is wider than the pane, or the document is wider than the window; the form behind Record a closing offers "Put right"; the photograph of the pane cannot be written; the approval sends anything but one `approve_proposal`, or it is not carried out; the proposal stays; the violation does not read "Put right" with who closed it and the link to the photograph that shows it, or still offers a button; or it still stands among the open violations;
// no_claim=Chromium only; one closing, the first of the five by its home's label and then its kind. That a closing is not offered for approval while a proposed finding of its kind waits on a later photograph is the page tests' and the server's: the seed leaves no such violation. Whether the lawn was put right is the picture's to show and no test's.
test("a manager approves a proposed closing beside its two pictures, side by side in a wide window and one under the other on a telephone", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [february, march] = rounds();
  const { home, kind } = chooseReadingRows().approvedClosing;
  const manager = labelOf(managerEmail());
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  const pane = await openViolation(page, under, { home, kind });
  const open = page.url();
  const state = pane.locator(".inspection-violation-state .pill");
  await expect(state).toHaveText("Notice made");
  await expect(
    pane.getByRole("heading", {
      name: "Proposed closing",
      exact: true,
      level: 3,
    }),
  ).toBeVisible();
  const proposed = pane.locator(".inspection-proposed-closing");
  await expect(proposed).toHaveCount(1);
  await expect(proposed.locator(".inspection-proposed-words")).toHaveText(
    PROPOSED_FROM_READINGS,
  );
  const compared = proposed.locator(".inspection-compare figure");
  await expect(compared).toHaveCount(2);
  await expect(compared.locator("figcaption")).toHaveText([
    "Last seen",
    "Later",
  ]);
  const pictures = compared.locator("img.inspection-picture");
  await expect(pictures).toHaveCount(2);
  await expect(pictures.nth(0)).toHaveAttribute(
    "alt",
    pictureOf(home, february.walkedOn),
  );
  await expect(pictures.nth(1)).toHaveAttribute(
    "alt",
    pictureOf(home, march.walkedOn),
  );
  await expectDecoded(pictures.nth(0), "the picture last seen");
  await expectDecoded(pictures.nth(1), "the later picture");
  await expect(proposed.getByRole("button")).toHaveText(["Approve", "Reject"]);

  // In a wide window, side by side: the first ends where the second
  // begins or before it, and the two begin at one height.
  await expectDrawnInside(pictures.nth(0), pane, "the picture last seen");
  await expectDrawnInside(pictures.nth(1), pane, "the later picture");
  const [lastSeen, later] = [
    await pictures.nth(0).boundingBox(),
    await pictures.nth(1).boundingBox(),
  ];
  expect((lastSeen?.x ?? 0) + (lastSeen?.width ?? 0)).toBeLessThanOrEqual(
    (later?.x ?? 0) + 0.5,
  );
  expect(Math.abs((lastSeen?.y ?? 0) - (later?.y ?? -100))).toBeLessThanOrEqual(
    1,
  );
  await expectNoSidewaysScroll(page, "a proposed closing in a wide window");
  await photograph(page, PROPOSED_CLOSING);

  // While the proposal waits, the form that closes by hand does not
  // offer "Put right": that closing is the proposal's to decide.
  const closer = pane.getByRole("button", {
    name: "Record a closing",
    exact: true,
  });
  const form = pane.locator("form.inspection-form");
  await closer.click();
  await expect(form.getByRole("radio")).toHaveCount(1);
  await expect(
    form.getByRole("radio", { name: "Withdrawn", exact: true }),
  ).toBeFocused();
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(closer).toBeFocused();

  // On a telephone, one under the other: the second begins under the end
  // of the first, at the same left edge, and nothing moves the page
  // sideways.
  await page.setViewportSize(TELEPHONE);
  await expectDecoded(pictures.nth(0), "the picture last seen, small");
  await expectDecoded(pictures.nth(1), "the later picture, small");
  await expectDrawnInside(pictures.nth(0), pane, "the picture last seen");
  await expectDrawnInside(pictures.nth(1), pane, "the later picture");
  const [above, below] = [
    await pictures.nth(0).boundingBox(),
    await pictures.nth(1).boundingBox(),
  ];
  expect(below?.y ?? 0).toBeGreaterThanOrEqual(
    (above?.y ?? 0) + (above?.height ?? 0),
  );
  expect(Math.abs((above?.x ?? 0) - (below?.x ?? -100))).toBeLessThanOrEqual(1);
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window).toBe(TELEPHONE.width);
  expect(widths.document).toBeLessThanOrEqual(widths.window);
  await page.setViewportSize(WIDE);
  await expect(page).toHaveURL(open);
  expect(sent).toEqual([]);

  // Approve: one command, carried out, and the violation is closed as
  // put right by the manager.
  await proposed.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(proposed).toHaveCount(0);
  expect(sent).toEqual(["POST /api/commands/approve_proposal 200"]);
  await expect(state).toHaveText("Put right");
  const closing = pane.locator(".inspection-closing");
  await expect(closing.locator(".inspection-closing-reason")).toHaveText(
    "Put right",
  );
  await expect(closing.locator(".inspection-closing-by")).toContainText(
    `Closed by ${manager} on `,
  );
  await expect(
    closing.getByRole("link", {
      name: "Photograph that shows it",
      exact: true,
    }),
  ).toHaveAttribute(
    "href",
    new RegExp(
      `^${under}/inspections/rounds/[0-9a-f-]{36}\\?photograph=[0-9a-f-]{36}$`,
    ),
  );
  // A closed violation offers nothing, and has left the open ones.
  await expect(pane.getByRole("button")).toHaveCount(0);
  await expect(violationRow(page, home, kind)).toHaveCount(0);
  await expect(main.getByRole("alert")).toHaveCount(0);
  expect(sent).toEqual(["POST /api/commands/approve_proposal 200"]);
});

// protects=a refused approval: on the photograph of March that a second proposed closing names, a manager records by hand a finding of that violation's kind, which is added to the violation; the approval of the closing is then refused, the page says so in the words of `still_seen` and, under them, that the proposal can no longer be carried out, with Reject alone; and the manager rejects it, which leaves the violation open with its two sightings;
// fails_when=the photograph does not read "Nothing found", read by the agent; the form behind Record a finding does not offer the violation's kind, does not say that the home has an open violation of it, first seen on February's day, or does not close once the finding is recorded; the finding's link does not lead to the home's violation of that kind with two sightings, the second the manager's, and the proposed closing still waiting with Approve and Reject; the approval is answered anything but 409; the page does not show "That photograph holds a finding of this kind." as an alert and "This proposal can no longer be carried out. Reject it." under it, still offers Approve, or offers anything but Reject; the violation is closed; the rejection is not carried out or the proposal stays; the violation does not stay open, with its buttons; or the page sends anything but the three calls and the refused one, in their order;
// no_claim=Chromium only, at 1440 by 960; one refusal, `still_seen`, the handler's first for a photograph that holds a finding of the kind; the other refusals of an approval, `finding_waits`, `premise_changed`, `not_later` and `pickup_day`, are the server's tests and the page tests'.
test("an approval that is refused shows the refusal's words and Reject alone: a finding by hand on the photograph a proposed closing names, and the closing is then rejected", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [february, march] = rounds();
  const { home, kind, observation } = chooseReadingRows().refusedClosing;
  const rule = ruleOf(kind);
  const manager = labelOf(managerEmail());
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The home's photograph of March, which the agent read with nothing
  // found and which the proposed closing names.
  await openRound(page, under, march.walkedOn);
  await underShow(page, "Nothing found");
  const pane = await openPhotograph(page, home);
  await expect(readingOfPane(pane)).toHaveText([NOTHING_FOUND]);
  await expect(stateOf(pane)).toHaveText("Nothing found");
  await expect(pane.locator("ul.inspection-findings")).toHaveCount(0);

  // A finding of the violation's kind, by hand: the form says that the
  // home has an open violation of it.
  const opener = pane.getByRole("button", {
    name: "Record a finding",
    exact: true,
  });
  const form = pane.locator("form.inspection-form");
  await opener.click();
  const field = form.getByRole("combobox", { name: "Kind", exact: true });
  await expect(field).toBeFocused();
  await field.selectOption({ label: KIND_NAME[kind] });
  await expectRuleText(form, rule);
  await expect(form.locator(".inspection-finding-open")).toHaveText(
    `This home has an open violation for this kind, first seen on ${dayInWords(february.walkedOn)}. The finding is added to it.`,
  );
  await form
    .getByRole("textbox", { name: "What is seen", exact: true })
    .fill(SEEN_BY_HAND[kind]);
  await form.getByRole("button", { name: "Record", exact: true }).click();
  await expect(form).toHaveCount(0);
  expect(sent).toEqual(["POST /api/commands/record_inspection_finding 200"]);
  await expect(stateOf(pane)).toHaveText("Finding recorded");
  const findings = pane.locator("ul.inspection-findings > li");
  await expect(findings).toHaveCount(1);
  await expect(findings.locator(".inspection-finding-by")).toHaveText(
    `Recorded by ${manager}`,
  );

  // The violation: two sightings now, and the proposal still waits.
  await findings.getByRole("link", { name: "Violation", exact: true }).click();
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
  ).toBeVisible();
  const state = violation.locator(".inspection-violation-state .pill");
  await expect(state).toHaveText("Notice made");
  const sightings = violation.locator("ol.inspection-sightings > li");
  await expect(sightings).toHaveCount(2);
  await expect(
    sightings.locator(".inspection-sighting-observation"),
  ).toHaveText([observation, SEEN_BY_HAND[kind]]);
  await expect(sightings.nth(1).locator(".inspection-sighting-by")).toHaveText(
    `Recorded by ${manager}`,
  );
  const proposed = violation.locator(".inspection-proposed-closing");
  await expect(proposed).toHaveCount(1);
  await expect(proposed.locator(".inspection-proposed-words")).toHaveText(
    PROPOSED_FROM_READINGS,
  );
  await expect(proposed.getByRole("button")).toHaveText(["Approve", "Reject"]);

  // Approve: refused, and the page says so and offers Reject alone.
  await proposed.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(proposed.getByRole("alert")).toHaveText(STILL_SEEN);
  await expect(proposed.locator(".inspection-decide-stuck")).toHaveText(
    NO_LONGER,
  );
  await expect(proposed.getByRole("button")).toHaveText(["Reject"]);
  expect(sent).toEqual([
    "POST /api/commands/record_inspection_finding 200",
    "POST /api/commands/approve_proposal 409",
  ]);
  // The words of the refusal stand above the sentence, in the page.
  const [words, stuck] = [
    await proposed.getByRole("alert").boundingBox(),
    await proposed.locator(".inspection-decide-stuck").boundingBox(),
  ];
  expect((words?.y ?? 0) + (words?.height ?? 0)).toBeLessThanOrEqual(
    (stuck?.y ?? 0) + 0.5,
  );
  await expect(state).toHaveText("Notice made");
  await expect(violation.locator(".inspection-closing")).toHaveCount(0);

  // Reject: carried out, and the violation stays open, with its buttons.
  await proposed.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(proposed).toHaveCount(0);
  expect(sent).toEqual([
    "POST /api/commands/record_inspection_finding 200",
    "POST /api/commands/approve_proposal 409",
    "POST /api/commands/reject_proposal 200",
  ]);
  await expect(state).toHaveText("Notice made");
  await expect(sightings).toHaveCount(2);
  await expect(
    violation.locator(".inspection-violation-acts").getByRole("button"),
  ).toHaveText(["Make a notice", "Record a closing"]);
  await expect(violationRow(page, home, kind)).toHaveCount(1);
  await expect(main.getByRole("alert")).toHaveCount(0);
});

// protects=criterion 16 of the piece, as a browser shows it, and what the file leaves: the Agents page shows the Inspection agent's card the fifth of nine, before the Owner reply agent's (docs/specs/m4-2-2-owner-reply-agent.md), the Homeowner assistant's (docs/specs/m4-3-homeowner-assistant.md), the Architectural request agent's (docs/specs/m4-8-architectural-request-agent.md) and the Onboarding agent's (docs/specs/m5-1-association-onboarding.md), none of which has done anything when this file runs, with what the agent did and what became of its proposals once this file has decided four of them; it lists a run for each reading that proposed or handed its photograph to a person and none for a reading that found nothing; each run reads its photograph's state and, under Detail, the last thing its record shows; a run's own page names the photograph as a link into its round, with a step for the reading and one for the finding it proposed; and Work, the round and the violations hold what still waits;
// fails_when=the page does not hold nine cards with the Inspection agent's the fifth, the Owner reply agent's the sixth, the Homeowner assistant's the seventh, the Architectural request agent's the eighth and the Onboarding agent's the ninth; that card's rows are not "Photographs read" 96, "Nothing found" 88 and "Handed to a person" 3, "Findings proposed" 5 with 3 to decide, 1 carried out as proposed and 1 rejected, and "Closings proposed" 5 with the same three under it, or the card holds a pill, a percentage or a rate; the runs of the agent are not the eight photographs that were not passed as clean; a run is not named by the association, its home and the round's day, or does not read "Finding recorded" for the approved finding with who approved it, "Nothing found" for the rejected one with who rejected it and for the covered picture that was looked at with the reason it was handed over, "Needs a person" for the two that still need one, with the reason and for another home's number the digits, or "Finding proposed" with the kind and "To decide" for the three that wait; the photograph of the page cannot be written; the run of the approved finding does not open at an address of its own with the agent's name, the photograph as a link to its place in the round, "Finding recorded", the two steps with the kind and who approved, and a trail that holds the agent's proposal, the record of the reading and the approval; Work does not hold the six proposals that still wait, one line of two photographs that need a person and one violation that needs a notice; the round does not open on those five photographs; the open violations are not twelve, one of them needing a notice; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960; the counts are what the seed and this file's six tests before it leave, so it rests on them; the day a person decided is the day the test ran, and is held only to be a day in words; the order of the runs and of a trail's entries is not held; that the card asks the database a fixed number of times is the server's test.
test("the Agents page shows the Inspection agent's card fifth, a run for each reading that was not passed as clean, and Work holds what still waits", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [, march] = rounds();
  const left = readingsLeft();
  const chosen = chooseReadingRows();
  const waiting = leftWaiting();
  const name = association().name;
  const manager = labelOf(managerEmail());
  const read = left.photographs - left.passedOver.length;
  const handedOver = left.covered.length + left.otherNumber.length;
  // A day in words, as a page writes the day a person decided.
  const someDay = "[A-Z][a-z]{2} [0-9]{1,2}, [0-9]{4}";
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  await page.goto("/agents");
  await expect(heading(page, "Agents")).toBeVisible();
  await expect(
    heading(page, "What became of each agent's proposals", 2),
  ).toBeVisible();

  // Nine cards, and the Inspection agent's is the fifth: the sixth is
  // the Owner reply agent's, the seventh the Homeowner assistant's, the
  // eighth the Architectural request agent's and the ninth the Onboarding
  // agent's, and none of the four has done anything yet.
  const cards = main.locator("section.agent-card");
  await expect(cards).toHaveCount(9);
  await expect(cards.nth(4).locator("h3")).toHaveText(AGENT);
  await expect(cards.nth(5).locator("h3")).toHaveText("Owner reply agent");
  await expect(cards.nth(6).locator("h3")).toHaveText("Homeowner assistant");
  await expect(cards.nth(7).locator("h3")).toHaveText(
    "Architectural request agent",
  );
  await expect(cards.nth(8).locator("h3")).toHaveText("Onboarding agent");
  const card = main.getByRole("region", { name: AGENT, exact: true });
  await expect(card).toHaveCount(1);
  await expect(card.locator("p.agent-card-line")).toHaveCount(1);
  const counts = card.locator("dl > div");
  const held: [string, string][] = [];
  for (let place = 0; place < (await counts.count()); place += 1) {
    held.push([
      (await counts.nth(place).locator("dt").textContent()) ?? "",
      (await counts.nth(place).locator("dd").textContent()) ?? "",
    ]);
  }
  // What the agent did, which nothing a person does changes; and what
  // became of what it proposed: this file approved one finding and one
  // closing, and rejected one of each.
  expect(held).toEqual([
    ["Photographs read", String(read)],
    ["Nothing found", String(left.nothingFound.length)],
    ["Handed to a person", String(handedOver)],
    ["Findings proposed", String(left.findings.length)],
    ["To decide", String(waiting.findings.length)],
    ["Carried out as proposed", "1"],
    ["Rejected", "1"],
    ["Closings proposed", String(left.closings.length)],
    ["To decide", String(waiting.closings.length)],
    ["Carried out as proposed", "1"],
    ["Rejected", "1"],
  ]);
  expect([read, left.nothingFound.length, handedOver]).toEqual([96, 88, 3]);
  expect([waiting.findings.length, waiting.closings.length]).toEqual([3, 3]);
  // No rate, no percentage, no score and no pill.
  const words = ((await card.textContent()) ?? "").toLowerCase();
  expect(words).not.toContain("%");
  expect(words).not.toContain("rate");
  expect(words).not.toContain("score");
  expect(words).not.toContain("accuracy");
  await expect(card.locator(".pill")).toHaveCount(0);

  // The runs of the agent: one for each photograph it did not pass as
  // clean, each with its photograph's state and what its record shows
  // last. A reading that found nothing is no run.
  const runs = main.locator("table.runs tbody tr").filter({
    has: page.getByRole("cell", { name: AGENT, exact: true }),
  });
  const runOf = (home: Home) =>
    runs.filter({
      has: page.getByRole("link", {
        name: `${name} · ${home.label} · ${dayInWords(march.walkedOn)}`,
        exact: true,
      }),
    });
  const by = inPattern(manager);
  const wanted: { home: Home; state: string; detail: RegExp }[] = [
    {
      home: chosen.approvedFinding.home,
      state: "Finding recorded",
      detail: new RegExp(
        `^${KIND_NAME[chosen.approvedFinding.kind]} · Approved by ${by} on ${someDay}$`,
      ),
    },
    {
      home: chosen.rejectedFinding.home,
      state: "Nothing found",
      detail: new RegExp(
        `^${KIND_NAME[chosen.rejectedFinding.kind]} · Rejected by ${by} on ${someDay}$`,
      ),
    },
    {
      home: chosen.lookedAt,
      state: "Nothing found",
      detail: new RegExp(`^${inPattern(COVERED)}$`),
    },
    ...left.covered
      .filter((home) => home.key !== chosen.lookedAt.key)
      .map((home) => ({
        home,
        state: "Needs a person",
        detail: new RegExp(`^${inPattern(COVERED)}$`),
      })),
    ...left.otherNumber.map(({ home, shown }) => ({
      home,
      state: "Needs a person",
      detail: new RegExp(
        `^${inPattern(OTHER_NUMBER)} · Number read: ${shown}$`,
      ),
    })),
    ...waiting.findings.map(({ home, kind }) => ({
      home,
      state: "Finding proposed",
      detail: new RegExp(`^${KIND_NAME[kind]} · To decide$`),
    })),
  ];
  expect(wanted).toHaveLength(notFinished().length);
  await expect(runs).toHaveCount(wanted.length);
  for (const one of wanted) {
    const run = runOf(one.home);
    const where = `the run of ${one.home.label}`;
    await expect(run, where).toHaveCount(1);
    await expect(run.locator("td").nth(2), where).toHaveText(one.state);
    await expect(run.locator("td").nth(3), where).toHaveText(one.detail);
  }
  await expectNoSidewaysScroll(page, "the agents");
  await photographPage(page, AGENTS_CARD);

  // The run of the approved finding, at its own address: the photograph
  // as a link into its round, its state, and its two steps.
  const approved = chosen.approvedFinding;
  await runOf(approved.home).locator("a.row-link").click();
  await expect(page).toHaveURL(/\/agents\/photograph-reading:[0-9a-f-]{36}$/);
  await expect(heading(page, AGENT, 2)).toBeVisible();
  await expect(main.locator("section.agent-card")).toHaveCount(0);
  const trigger = main.locator(".run-trigger");
  await expect(trigger.locator(".run-trigger-subject")).toHaveText(
    `${name} · ${approved.home.label} · ${dayInWords(march.walkedOn)}`,
  );
  await expect(
    trigger.getByRole("link", {
      name: `${approved.home.label} · ${dayInWords(march.walkedOn)}`,
      exact: true,
    }),
  ).toHaveAttribute(
    "href",
    new RegExp(
      `^${under}/inspections/rounds/[0-9a-f-]{36}\\?photograph=[0-9a-f-]{36}$`,
    ),
  );
  await expect(main.locator("p.pill")).toHaveText("Finding recorded");
  const steps = main.locator("table.run-steps tbody tr");
  await expect(steps).toHaveCount(2);
  await expect(steps.nth(0).locator(".step-task")).toContainText(
    "Read the photograph",
  );
  await expect(steps.nth(0).locator(".step-result")).toHaveText(
    KIND_NAME[approved.kind],
  );
  await expect(steps.nth(1).locator(".step-task")).toContainText(
    "Propose a finding",
  );
  await expect(steps.nth(1).locator(".step-result")).toHaveText(
    new RegExp(
      `^${KIND_NAME[approved.kind]} · Approved by ${by} on ${someDay}$`,
    ),
  );
  await expect(steps.nth(0)).toHaveClass("step done");
  await expect(steps.nth(1)).toHaveClass("step done");
  // Its trail: the agent's proposal, the record of the reading, and the
  // manager's approval.
  const trail = await cellsOf(main.locator("table.audit"));
  const said = trail.map((cells) => `${cells[2]} | ${cells[3]}`);
  expect(said).toContain("Record a finding | Proposed");
  expect(said).toContain("Recorded the reading of a photograph | Done");
  expect(said).toContain("Approved a proposal | Done");
  expect(
    trail.filter((cells) => cells[1] === manager).length,
  ).toBeGreaterThanOrEqual(1);
  expect(
    trail.filter((cells) => cells[1] === AGENT).length,
  ).toBeGreaterThanOrEqual(1);

  // What still waits on Work: three findings and three closings to
  // decide, two photographs that need a person, and the violation the
  // approved finding opened, which needs a notice.
  await openWork(page);
  const stillProposed = [
    ...waiting.findings.map((one) => findingOnWork(one, march.walkedOn)),
    ...waiting.closings.map((one) => closingOnWork(one)),
  ];
  expect(stillProposed).toHaveLength(6);
  const proposals = cardOfWork(page, "Proposals to decide");
  await expect(proposals.locator("caption")).toHaveText(
    new RegExp(`^Proposals to decide\\s*${stillProposed.length}$`),
  );
  expect(
    (await texts(proposals.locator("tbody tr a.row-link"))).sort(),
  ).toEqual([...stillProposed].sort());
  expect(waiting.needPerson).toHaveLength(2);
  await expect(
    cardOfWork(page, "Photographs that need a person").getByRole("link", {
      name: `${waiting.needPerson.length} photographs need a person, round of ${dayInWords(march.walkedOn)}`,
      exact: true,
    }),
  ).toHaveCount(1);
  await expect(
    cardOfWork(page, "Violations that need a notice").getByRole("link", {
      name: "1 violation needs a notice",
      exact: true,
    }),
  ).toHaveCount(1);

  // The round opens on the five photographs that are not finished.
  await openRound(page, under, march.walkedOn);
  const rows = photographRows(page);
  const unfinished = [
    ...waiting.needPerson,
    ...waiting.findings.map((one) => one.home),
  ].sort((one, other) => (one.label < other.label ? -1 : 1));
  await expect(rows).toHaveCount(unfinished.length);
  expect(await texts(rows.locator("a.row-link"))).toEqual(labels(unfinished));

  // The violations: as many are open as the world's file leaves open,
  // since this file opened one and closed one, and one needs a notice.
  await page.goto(`${under}/inspections/violations`);
  const violations = main.locator("table.inspection-violations tbody tr");
  await expect(violations).toHaveCount(fileCounts().open);
  await page.goto(`${under}/inspections/violations?status=to_notice`);
  await expect(violations).toHaveCount(1);
  await expect(violationRow(page, approved.home, approved.kind)).toHaveCount(1);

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

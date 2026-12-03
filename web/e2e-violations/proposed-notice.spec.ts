import { mkdirSync, rmSync, statSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  association,
  companyName,
  dayInWords,
  dayOfALetter,
  type FollowedViolation,
  followedViolation,
  managerEmail,
  type RuleKind,
  ruleOf,
} from "../e2e/inspections-rows";
import { associationPath } from "../e2e/zz-staff";

// A violation that is followed, decided by a person in a real browser
// (docs/specs/s3-a-violation-followed.md, "The gate", and acceptance
// criterion 18).
//
// It runs alone, by `playwright.violations.config.ts`, after every other
// browser file but the inbox's, and directly after
// `scripts/check_violation_follow.sh` has run a worker that follows the
// violations of the loaded world. That worker, as the Inspection agent,
// has proposed the next notice of each violation whose condition was
// recorded again on a round walked after its notice's day to put it
// right, each dated the day of UTC on which it was proposed, and each
// waits. The files that run before the script meet no proposed notice.
// One browser file runs after this one, the invoice inbox's own, which
// opens no inspection.
//
// As the manager the world assigns the association, in one test: the
// violations, by the page's own link; the violation the world's file
// records again in its second round and gives no second notice, opened
// from the list; the heading "Proposed notice", the sentence with its two
// days, the letter as it would be made and the picture last seen; and
// the approval, after which the pane holds notice 2 and no proposed
// notice.
//
// The approval can never be taken back: a decision and a notice are
// never changed or deleted. So, like the other browser files that issue
// commands, this one passes once for each database `make check` builds.
// Which row it changes is `e2e/inspections-rows.ts`'s to say, from the
// world's files alone; what the page should say is taken from those
// files and from the words the specs write out, and never from the page.
// No home's label, no street, no observation and no day of the world is
// written here. The proposal's own two days are no days of the world:
// the first is the day the worker proposed it, which is worked out here
// from this file's own clock, in UTC, and never from the browser's, whose
// zone is Los Angeles's.
const WIDE = { width: 1440, height: 960 };

// A picture the world draws, as a browser decodes it.
const PICTURE = { width: 800, height: 600 };

const LOOK_DIR = "/repo/var/look";

// The one photograph this file writes, numbered after the last of the
// other browser files: the violation's pane with its proposed notice.
const THE_PROPOSED_NOTICE = "119-violation-proposed-notice";
const NAMES = [THE_PROPOSED_NOTICE];

// The photographs this run has taken, by name.
const taken: string[] = [];

// The three kinds of the world's first file by their names on a page, and
// the words a letter has for each after "about".
const KIND_NAME: Record<RuleKind, string> = {
  lawn: "Lawn",
  trash_containers: "Trash containers",
  vehicles: "Vehicles",
};
const ABOUT: Record<RuleKind, string> = {
  lawn: "the lawn",
  trash_containers: "trash containers",
  vehicles: "vehicles",
};

// The name the runner gives its agent, in whose name a notice is proposed.
const AGENT = "Inspection agent";

// How many days the spec says the world's first notice gives to put a
// thing right. A proposed notice gives as many as the last notice gave.
const DAYS_TO_PUT_RIGHT = 14;

// The milliseconds of a day.
const A_DAY = 86_400_000;

// What the page sends for an approval, answered 200.
const APPROVED = "POST /api/commands/approve_proposal 200";

// The photograph is taken in the zone of Los Angeles, as the look's are
// (look rule 10). No day of this page moves with the zone: the page
// writes a day from its text alone.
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

/** The first moment of a day written YYYY-MM-DD, in UTC. */
function momentOf(day: string): number {
  const [year = 0, month = 1, date = 1] = day.split("-").map(Number);
  return Date.UTC(year, month - 1, date);
}

/** The day of UTC a moment is in, written YYYY-MM-DD. */
function utcDay(moment: number): string {
  return new Date(moment).toISOString().slice(0, 10);
}

/** The day so many days after a day, or before it for a number below
 * zero. The calendar is this file's own: the pages' is not used. */
function daysAfter(day: string, days: number): string {
  return utcDay(momentOf(day) + days * A_DAY);
}

/** How many days the second of two days is after the first. */
function daysBetween(first: string, second: string): number {
  return (momentOf(second) - momentOf(first)) / A_DAY;
}

/** The sentence of a proposed second notice: who proposed it, the
 * notice's number and its two days in words, the second so many days
 * after the first. */
function sentenceOf(noticeDate: string, days: number): string {
  return `Proposed by ${AGENT}: notice 2, dated ${dayInWords(noticeDate)}, to put right by ${dayInWords(daysAfter(noticeDate, days))}.`;
}

/** A notice as the pane lists it: its number and its two days in words. */
function noticeLine(number: number, noticeDate: string, cureBy: string) {
  return `Notice ${number}, dated ${dayInWords(noticeDate)}, to put right by ${dayInWords(cureBy)}`;
}

/**
 * The letter of the violation's second notice for two days, paragraph by
 * paragraph, as the first piece's spec writes a letter out
 * (docs/specs/m4-7-1-inspections.md, "The letter"), from the world's own
 * files: who writes and on whose behalf, the day, the home, the notice's
 * number and what it is about, what was seen on the first round and, in
 * one more sentence after a space, what was seen again on the second,
 * the rule's section with its source, the day to put it right by, and
 * the last line.
 */
function secondNotice(
  followed: FollowedViolation,
  noticeDate: string,
  cureBy: string,
): string[] {
  const company = companyName();
  const walked = association();
  const rule = ruleOf(followed.kind);
  const { home } = followed;
  const [first, again] = followed.sightings;
  return [
    `${company}\nOn behalf of ${walked.name}`,
    dayOfALetter(noticeDate),
    `To the owner of ${home.label}, ${home.street}, ${walked.city} ${walked.postalCode}`,
    `Notice 2 about ${ABOUT[followed.kind]}`,
    `On ${dayOfALetter(first.walkedOn)}, during an inspection of the community, this was seen at the home: ${first.observation} It was seen again on ${dayOfALetter(again.walkedOn)}: ${again.observation}`,
    `${rule.documentTitle}, section ${rule.number}, ${rule.heading}, says:`,
    rule.body,
    `Please put this right by ${dayOfALetter(cureBy)}.`,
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

/** Photograph the whole page into var/look/ under `name`, over what is
 * there, once the header of the association and the four counts beside
 * the side links have arrived, so that a run's picture is a run's. */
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
  // From the page's top, and with the pointer out of the page's rows:
  // where it last pressed, a row would be drawn as one a person points at.
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.mouse.move(0, 0);
  await page.screenshot({ path, fullPage: true });
  expect(statSync(path).size, name).toBeGreaterThan(0);
  taken.push(name);
}

// protects=criterion 18 of the piece, as a browser shows it: once the worker has followed the violations of the loaded world, a manager opens the violations of the association, opens from the list the violation the world's file records again in its second round and gives no second notice, and reads under the heading "Proposed notice" the sentence that the Inspection agent proposes notice 2, dated the day of UTC on which the worker proposed it, to put right by the day as many days after it as the world's first notice gave, which are fourteen; the letter as it would be made, with both sightings' observations as the world's file has them, the notice's number and the two days in words; and the picture last seen. The manager approves, and the violation holds notice 2 with those two days and no proposed notice;
// fails_when=the world's first notice does not give fourteen days; the violations do not open by the page's link "Violations"; the list holds no row, or two, of that home and that kind, or the row's link does not open the violation beside the list under its kind, its home's label and its street; the pane does not hold the world's first notice alone; it lacks the heading "Proposed notice" or holds another number of proposed notices than one; the sentence is neither the one whose first day is the day of UTC of this file's clock nor the one whose first day is the day before, each with its second day as many days later as the world's first notice gave, or a second line stands under it, as a refusal's words would; the captions are not "The letter" and "Last seen"; a paragraph of the letter differs by a character from the letter written out here, whose fourth is "Notice 2 about vehicles", whose second and eighth hold the two days in words and whose fifth holds the first sighting's observation and then the second's, each after its round's day; the picture is not the home's of the second round, decoded to 800 by 600, with its stored size and its alternative text, inside the pane; the buttons are not Approve and Reject; the document is wider than the window; the photograph of the pane cannot be written; the page sends anything before the approval; the approval sends anything but one `approve_proposal`, or it is not carried out; the proposed notice or its heading stays in that home's pane, or the pane is then another's; the notices are not then the world's first and notice 2 with the proposal's two days; or an alert stands in the page;
// no_claim=Chromium only, at 1440 by 960; one violation of seed 1, whose proposal the gate's script left, with a look every five seconds and at any hour: the timer of days, the hours, the look's ten codes and what a course does after the approval are the server tests'. A day the worker proposed on that is two days of UTC or more before this file's clock fails here, on purpose: the file runs directly after its script. A rejection, a refusal with its words and Reject alone, a closed violation and a role that may not decide are the page tests' and the server's. No other violation is opened: what the script proposed for another home is not read here, and nothing here rests on where a row stands in the list. It passes once for a database: an approved proposal no longer waits.
test("a manager reads the notice proposed for the violation that was seen again, with its letter and its picture, approves it, and the violation holds notice 2", async ({
  page,
}) => {
  const sent = watchSent(page);
  const followed = followedViolation();
  const { home, kind, firstNotice } = followed;
  const [, again] = followed.sightings;
  // A proposed notice gives as many days as the last notice gave: the
  // days between the world's first notice's two days, which are fourteen.
  const days = daysBetween(firstNotice.noticeDate, firstNotice.cureBy);
  expect(days).toBe(DAYS_TO_PUT_RIGHT);

  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The violations of the association, by the page's own link, and the
  // violation from the list, by its home's label and its kind.
  await page.goto(`${under}/inspections`);
  await main
    .getByRole("navigation", { name: "Inspections", exact: true })
    .getByRole("link", { name: "Violations", exact: true })
    .click();
  await expect(page).toHaveURL(new RegExp(`${under}/inspections/violations$`));
  const row = main
    .getByRole("table", { name: "Violations", exact: true })
    .getByRole("row")
    .filter({ has: page.getByRole("link", { name: home.label, exact: true }) })
    .filter({
      has: page.getByRole("cell", { name: KIND_NAME[kind], exact: true }),
    });
  await expect(row).toHaveCount(1);
  await row.getByRole("link", { name: home.label, exact: true }).click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/inspections/violations/[0-9a-f-]{36}$`),
  );
  // The pane is that home's, by the label and the street in its heading:
  // everything below is read inside it.
  const pane = main.locator(".inspection-pane");
  const ofTheHome = pane.getByRole("heading", {
    name: `${KIND_NAME[kind]}, ${home.label}, ${home.street}`,
    exact: true,
    level: 2,
  });
  await expect(ofTheHome).toBeVisible();

  // One notice so far: the world's first.
  const notices = pane.locator(
    "ol.inspection-notices > li .inspection-notice-line",
  );
  const theFirst = noticeLine(1, firstNotice.noticeDate, firstNotice.cureBy);
  await expect(notices).toHaveText([theFirst]);

  // The proposed notice, under its heading.
  const proposedHeading = pane.getByRole("heading", {
    name: "Proposed notice",
    exact: true,
    level: 3,
  });
  await expect(proposedHeading).toBeVisible();
  const proposed = pane.locator(".inspection-proposed-notice");
  await expect(proposed).toHaveCount(1);

  // The sentence: its first day is the day of UTC as this file's clock
  // has it when the sentence is read, or the day before, and its second
  // day as many days after it as the world's first notice gave. One line
  // alone: no words of a refusal stand under it.
  const words = proposed.locator(".inspection-proposed-words");
  await expect(words).toHaveCount(1);
  const said = ((await words.textContent()) ?? "").trim();
  const today = utcDay(Date.now());
  const mayBeOf = [today, daysAfter(today, -1)];
  expect(mayBeOf.map((day) => sentenceOf(day, days))).toContain(said);
  const noticeDate =
    mayBeOf.find((day) => sentenceOf(day, days) === said) ?? "";
  const cureBy = daysAfter(noticeDate, days);

  // The letter as it would be made for those two days, under its caption:
  // notice 2, the two days in words, and both sightings' observations as
  // the world's file has them.
  const figures = proposed.locator("figure.inspection-compared");
  await expect(figures.locator("figcaption")).toHaveText([
    "The letter",
    "Last seen",
  ]);
  const captioned = (words: string) =>
    figures.filter({ has: page.getByText(words, { exact: true }) });
  expect(await paragraphsOf(captioned("The letter"))).toEqual(
    secondNotice(followed, noticeDate, cureBy),
  );

  // The picture last seen: the home's of the second round, drawn.
  const picture = captioned("Last seen").locator("img.inspection-picture");
  await expectDecoded(picture, "the picture last seen");
  await expect(picture).toHaveAttribute(
    "alt",
    `Photograph of ${home.label}, ${home.street}, taken on ${dayInWords(again.walkedOn)}`,
  );
  await expectDrawnInside(picture, pane, "the picture last seen");
  await expect(proposed.getByRole("button")).toHaveText(["Approve", "Reject"]);
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window).toBe(WIDE.width);
  expect(widths.document).toBeLessThanOrEqual(widths.window);
  await photograph(page, THE_PROPOSED_NOTICE);
  expect(sent).toEqual([]);

  // Approve: one command, carried out. The pane, still that home's, holds
  // notice 2 with the proposal's two days, and no proposed notice.
  await proposed.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(proposed).toHaveCount(0);
  await expect(proposedHeading).toHaveCount(0);
  await expect(ofTheHome).toBeVisible();
  expect(sent).toEqual([APPROVED]);
  await expect(notices).toHaveText([
    theFirst,
    noticeLine(2, noticeDate, cureBy),
  ]);
  await expect(main.getByRole("alert")).toHaveCount(0);
});

// protects=a run leaves the photograph of the list, so that the one the founder looks at is not an older run's;
// fails_when=the photograph was not taken in this run or was taken twice, or its file is missing or empty;
// no_claim=what the photograph shows is not looked at: the look is judged by eye.
test("leaves the one photograph of the list in var/look", () => {
  expect(taken).toEqual(NAMES);
  for (const name of NAMES) {
    expect(statSync(`${LOOK_DIR}/${name}.png`).size, name).toBeGreaterThan(0);
  }
});

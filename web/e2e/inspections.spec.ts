import { createHash } from "node:crypto";
import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  association,
  chooseRows,
  companyName,
  dayInWords,
  dayOfALetter,
  fileCounts,
  managerEmail,
  type RuleKind,
  type RuleOfFile,
  rounds,
  ruleOf,
  untouched,
  weekdayInWords,
  weekdayOf,
} from "./inspections-rows";
import { actorCell, inPattern, labelOf } from "./zz-names-file";
import { associationPath } from "./zz-staff";

// The inspections of an association, by hand, in a real browser
// (docs/specs/m4-7-1-inspections.md, acceptance criteria 23 and 24), in
// the world as `scripts/check_inspections.sh` leaves it: `assoc-001` with two
// rounds of a hundred photographs each, sixteen findings, fourteen
// violations, fifteen notices and two closings, twelve violations open
// and none waiting for a notice.
//
// As the manager the world assigns that association, in the order of the
// criterion: the two rounds' counts against the world's file; a finding
// on the home that shows a new lawn condition, which opens a violation
// that waits on Work; its notice, whose letter is the draft's, character
// by character; a finding on a home whose condition is still there, which
// is added to its violation; a closing as put right, with the two
// pictures side by side; a third round, to which a picture of the world
// is added, withdrawn and added again; the vehicles rule line once more as
// it stands; and the seven commands' phrases in the Audit log.
//
// Nothing of this can be taken back: a row of these tables is never
// changed or deleted. So, like the browser files before it, this one
// passes once for each database `make check` builds, and its first seven
// tests rest on each other in the order they are written. A second run
// fails at its first test, since the home then holds its finding. The
// eighth test sends nothing: it holds a list's table to its card beside
// what is open, in a wide window. Nor does the ninth, which is criterion
// 24: under print media a letter's page shows the letter and its
// photograph and nothing else. It reads the first notice of a violation
// that no test of this file changes, which the world's company made, so
// it reads the same after the tests before it as it would before them.
//
// Which rows it changes is `inspections-rows.ts`'s to say, from the
// world's files alone; what a page should say is taken from those files
// and from the words the spec writes out, and never from the page. No
// name of the world is written here.
const WIDE = { width: 1440, height: 960 };

// A picture the world draws, as a browser decodes it.
const PICTURE = { width: 800, height: 600 };

// The names of the three kinds on a page, and the words a letter has for
// each after "about" (the spec's "The three kinds" and "The letter").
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

// What this file says was seen: made-up sentences, written for it.
const SEEN_ON_THE_NEW_LAWN =
  "Grass and weeds stand above the door's sill across the whole front yard.";
const SEEN_AGAIN: Record<RuleKind, string> = {
  lawn: "Grass and weeds still stand above the door's sill.",
  trash_containers: "The containers still stand in view from the street.",
  vehicles: "The vehicle still stands where it stood at the first round.",
};
const WHY_WITHDRAWN = "It was added to this round by mistake.";

// The days of the notice this file makes: two days after the second
// round, with fourteen days to put the lawn right, as the world's company
// dates its own.
const NOTICE_DATE = "2025-03-12";
const CURE_BY = "2025-03-26";

// The day of the round this file starts.
const NEW_ROUND = "2025-04-07";

// How many photographs a round's list asks for at a time.
const PAGE_OF_A_ROUND = 50;

// The sentences the page says, word for word.
const NO_FINDING_SAYS_ONLY =
  "“Nothing found” and “Not read” each say only that no finding is recorded here.";
const WITHDRAWN_IS_NOT_DELETED =
  "A withdrawn photograph is shown to nobody and cannot be used. It is not deleted.";

// The entries this file leaves in the Audit log, the newest first: the
// phrase of each, its command's name as stored, and whether the entry
// links to what it names. An entry that names a withdrawn photograph
// links nowhere, and neither does the withdrawal.
const LEFT_IN_THE_LOG: [string, string, boolean][] = [
  ["Recorded an inspection rule", "record_inspection_rule", true],
  ["Added an inspection photograph", "add_inspection_photograph", true],
  [
    "Withdrew an inspection photograph",
    "withdraw_inspection_photograph",
    false,
  ],
  ["Added an inspection photograph", "add_inspection_photograph", false],
  ["Started an inspection round", "start_inspection_round", true],
  ["Closed a violation", "close_violation", true],
  ["Recorded a finding", "record_inspection_finding", true],
  ["Made a violation notice", "make_violation_notice", true],
  ["Recorded a finding", "record_inspection_finding", true],
];

test.use({ viewport: WIDE });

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

/** The links among the three that are marked as the view a person is in:
 * one, by the spec. */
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

/** The document is no wider than the window: nothing moves the page
 * sideways (look rule 6). */
async function expectNoSidewaysScroll(page: Page, where: string) {
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.document, where).toBeLessThanOrEqual(widths.window);
}

/**
 * A picture arrived and is what the world drew: the browser has decoded
 * it, to 800 by 600 pixels, and its element holds the stored width and
 * height, so that nothing moved when it came. A picture that did not load
 * is complete with no width, and fails here.
 */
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

/** The card of Work that holds the violations that wait for a notice. */
function violationsThatWait(page: Page): Locator {
  return page
    .getByRole("main")
    .locator("table.work")
    .filter({
      has: page.locator("caption", {
        hasText: "Violations that need a notice",
      }),
    });
}

/** Everybody's work, drawn: at least one card of another kind is there,
 * so that a card that is missing is missing and not still loading. */
async function openWork(page: Page): Promise<void> {
  await page.goto("/work?scope=all");
  await expect(heading(page, "Work")).toBeVisible();
  await expect(
    page.getByRole("main").locator("table.work").first(),
  ).toBeVisible();
}

/** The rounds of the association, by the page's own link. */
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

/** The violations of the association under a choice of their filter,
 * chosen in the page. Returns the rows of the list. */
async function underStatus(page: Page, words: string): Promise<Locator> {
  const main = page.getByRole("main");
  await main
    .getByRole("combobox", { name: "Status", exact: true })
    .selectOption({ label: words });
  await expect(
    main
      .getByRole("combobox", { name: "Status", exact: true })
      .locator("option:checked"),
  ).toHaveText(words);
  return main.locator("table.inspection-violations tbody tr");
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

/** The rule of a kind as a form and a pane show it: its source on one
 * line, and under it the section's own text. */
async function expectRuleText(
  within: Locator,
  rule: RuleOfFile,
): Promise<void> {
  const text = within.locator(".inspection-rule-text");
  await expect(text.locator(".inspection-rule-source")).toHaveText(
    `${rule.documentTitle}, section ${rule.number}, ${rule.heading}`,
  );
  await expect(text.locator(".inspection-rule-body")).toHaveText(rule.body);
  // No amendment stands in the section's place.
  await expect(text.locator(".inspection-rule-replaced")).toHaveCount(0);
}

/**
 * The letter of a first notice, paragraph by paragraph, as the spec
 * writes it out under "The letter", from the world's own files: who
 * writes and on whose behalf, the day, the home, the notice's number and
 * its kind, what was seen and when, the rule's section with its source,
 * the day to put it right by, and the last line.
 */
function firstNotice(
  kind: RuleKind,
  home: { label: string; street: string },
  seenOn: string,
  seen: string,
): string[] {
  const company = companyName();
  const walked = association();
  const rule = ruleOf(kind);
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

// protects=criterion 23, its first part: a manager reads the two rounds of the association as the world's file has them, opens the round of March and the home that shows a new lawn condition, sees the drawn picture whole, holds it to the association's own section on the landscaping of a lot, and records a finding; the finding opens a violation, which stands under "Needs a notice" and as one line on Work, whose link leads to the violations under that filter; and before that finding nothing of this piece waits on Work;
// fails_when=the ninth tab does not lead to the page; the rounds' table does not hold the file's two days with 100 and 2, and 100 and 12; the round does not open on "Not finished" with the file's 98 photographs, 50 at a time; the home's label does not open its photograph beside the list, in the address, with its row marked; the picture is not decoded to 800 by 600, lacks its stored size or its alternative text, or is drawn wider than its pane or squeezed; the browser's Back does not return to the list as it stood, with its rows and its filter; the form does not open with the keyboard's place in Kind, does not show the section's title, number, heading and text from the world's documents once Lawn is chosen, does not close on Cancel or once the finding was recorded, or does not return the keyboard's place to its button; the page sends anything but one command, or the command is not carried out; the photograph still stands under "Not finished"; no violation of that home stands alone under "Needs a notice", first and last seen on the round's day with no notice; Work holds a card of this piece before the finding, or after it not one line "1 violation needs a notice" for the association whose link leads to the violations under `status=to_notice`; or the page is wider than the window;
// no_claim=Chromium only, at 1440 by 960; one home and one kind; the refusals of a finding, a finding that was taken back and a role that may not act are the page tests' and the server's; the count beside the side link Work is not read.
test("a manager reads the two rounds against the world's file and records a finding on a new lawn condition, which opens a violation that waits on Work", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [february, march] = rounds();
  // What the spec says the file holds, written out.
  expect([february.photographs, february.withFinding]).toEqual([100, 12]);
  expect([march.photographs, march.withFinding]).toEqual([100, 2]);
  const counts = fileCounts();
  expect(counts.open).toBe(12);
  const home = chooseRows().newLawn;
  const rule = ruleOf("lawn");
  const name = association().name;
  const manager = labelOf(managerEmail());
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // Before anything is recorded, nothing of this piece waits on Work.
  await openWork(page);
  await expect(violationsThatWait(page)).toHaveCount(0);

  // Into the page by the ninth tab of the association.
  await page.goto(`${under}/trial-balance`);
  const tab = page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Inspections", exact: true });
  await tab.click();
  await expect(page).toHaveURL(at(`${under}/inspections`));
  await expect(heading(page, "Inspections")).toBeVisible();
  await expect(tab).toHaveAttribute("aria-current", "page");
  await expect(views(page).getByRole("link")).toHaveText([
    "Rounds",
    "Violations",
    "Rules",
  ]);
  await expect(marked(page)).toHaveText(["Rounds"]);

  // The two rounds, the latest first, each with the file's two counts.
  const table = main.getByRole("table", { name: "Rounds", exact: true });
  await expect(table.getByRole("columnheader")).toHaveText([
    "Day walked",
    "Photographs",
    "With a finding",
  ]);
  await expect
    .poll(() => cellsOf(table))
    .toEqual([
      [
        dayInWords(march.walkedOn),
        String(march.photographs),
        String(march.withFinding),
      ],
      [
        dayInWords(february.walkedOn),
        String(february.photographs),
        String(february.withFinding),
      ],
    ]);

  // The round of March: it opens on what nobody has decided yet, the
  // photographs with no finding, fifty at a time.
  await table
    .getByRole("link", { name: dayInWords(march.walkedOn), exact: true })
    .click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/inspections/rounds/[0-9a-f-]{36}$`),
  );
  await expect(
    heading(page, `Round of ${dayInWords(march.walkedOn)}`, 2),
  ).toBeVisible();
  await expect(marked(page)).toHaveText(["Rounds"]);
  const show = main.getByRole("combobox", { name: "Show", exact: true });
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
  const undecided = march.photographs - march.withFinding;
  await expect(rows).toHaveCount(PAGE_OF_A_ROUND);
  const more = main.getByRole("button", { name: "Load more", exact: true });
  await more.click();
  await expect(rows).toHaveCount(undecided);
  await expect(more).toHaveCount(0);
  await expect(
    main.getByText(NO_FINDING_SAYS_ONLY, { exact: true }),
  ).toHaveCount(1);
  const round = page.url();
  const stood = await texts(rows.locator("a.row-link"));
  expect(stood).toHaveLength(undecided);
  expect(stood).toContain(home.label);

  // The home that shows a new lawn condition: its label opens its
  // photograph beside the list, and its row is marked.
  const row = await rowOfHome(page, home.label);
  await expect(row.locator(".inspection-street")).toHaveText(home.street);
  await expect(row.getByRole("cell").nth(1)).toHaveText("Not read");
  await row.getByRole("link", { name: home.label, exact: true }).click();
  await expect(page).toHaveURL(
    new RegExp(
      `${under}/inspections/rounds/[0-9a-f-]{36}\\?photograph=[0-9a-f-]{36}$`,
    ),
  );
  const open = page.url();
  await expect(row).toHaveClass("chosen");
  await expect(main.locator("tr.chosen")).toHaveCount(1);
  const pane = paneOf(page);
  await expect(
    pane.getByRole("heading", {
      name: `${home.label}, ${home.street}`,
      exact: true,
      level: 3,
    }),
  ).toBeVisible();

  // The picture, as the browser decoded it, in its pane at its size.
  const picture = pane.locator("img.inspection-picture");
  await expectDecoded(picture, "the photograph of the new lawn condition");
  await expect(picture).toHaveAttribute("alt", pictureOf(home, march.walkedOn));
  await expectDrawnInside(picture, pane, "the photograph in its pane");
  await expect(pane.locator(".inspection-photograph-fact").first()).toHaveText(
    `Walked on ${dayInWords(march.walkedOn)}`,
  );
  await expectNoSidewaysScroll(page, "a round with a photograph open");

  // The browser's Back: the list as it stood, with every row it had
  // loaded, under its filter, and no pane. Forward opens the photograph
  // again.
  await page.goBack();
  await expect(page).toHaveURL(round);
  await expect(pane).toHaveCount(0);
  await expect(main.locator("tr.chosen")).toHaveCount(0);
  await expect(rows).toHaveCount(undecided);
  expect(await texts(rows.locator("a.row-link"))).toEqual(stood);
  await expect(show.locator("option:checked")).toHaveText("Not finished");
  await page.goForward();
  await expect(page).toHaveURL(open);
  await expectDecoded(picture, "the photograph, opened again");

  // The form behind Record a finding: the keyboard's place is in its
  // first field, and Cancel closes it and returns the place to the button.
  const opener = pane.getByRole("button", {
    name: "Record a finding",
    exact: true,
  });
  const form = pane.locator("form.inspection-form");
  await opener.click();
  const kind = form.getByRole("combobox", { name: "Kind", exact: true });
  await expect(kind).toBeFocused();
  expect((await texts(kind.locator("option"))).sort()).toEqual(
    ["Choose a kind", ...Object.values(KIND_NAME)].sort(),
  );
  await expect(form.locator(".inspection-rule-text")).toHaveCount(0);
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(opener).toBeFocused();

  // Open again: under the chosen kind stands the association's own
  // section on the landscaping of a lot, as the world's documents have it.
  await opener.click();
  await expect(kind).toBeFocused();
  await kind.selectOption({ label: KIND_NAME.lawn });
  await expectRuleText(form, rule);
  // The home has no violation of the kind yet, and a lawn has no pickup
  // day.
  await expect(form.locator(".inspection-finding-open")).toHaveCount(0);
  await expect(form.locator(".inspection-finding-pickup")).toHaveCount(0);
  await form
    .getByRole("textbox", { name: "What is seen", exact: true })
    .fill(SEEN_ON_THE_NEW_LAWN);
  await form.getByRole("button", { name: "Record", exact: true }).click();

  // The form closes, the keyboard's place is on its button again, and the
  // photograph holds the finding.
  await expect(form).toHaveCount(0);
  await expect(opener).toBeFocused();
  const findings = pane.locator("ul.inspection-findings > li");
  await expect(findings).toHaveCount(1);
  await expect(findings.locator(".inspection-finding-kind")).toHaveText(
    KIND_NAME.lawn,
  );
  await expect(findings.locator(".inspection-finding-seen")).toHaveText(
    SEEN_ON_THE_NEW_LAWN,
  );
  await expect(findings.locator(".inspection-finding-by")).toHaveText(
    `Recorded by ${manager}`,
  );
  await expect(
    findings.getByRole("link", { name: "Violation", exact: true }),
  ).toHaveAttribute(
    "href",
    new RegExp(`^${under}/inspections/violations/[0-9a-f-]{36}$`),
  );
  expect(sent).toEqual(["POST /api/commands/record_inspection_finding 200"]);

  // The photograph has left the list of what nobody decided, and stands
  // under Finding recorded with its finding.
  await expect(rows).toHaveCount(undecided - 1);
  expect(await texts(rows.locator("a.row-link"))).not.toContain(home.label);
  await show.selectOption({ label: "Finding recorded" });
  await expect(page).toHaveURL(/\?state=finding_recorded&photograph=/);
  await expect(rows).toHaveCount(march.withFinding + 1);
  const recorded = await rowOfHome(page, home.label);
  await expect(recorded).toHaveClass("chosen");
  await expect(recorded.locator(".inspection-finding-kind")).toHaveText(
    KIND_NAME.lawn,
  );
  await expect(recorded.locator(".inspection-finding-seen")).toHaveText(
    SEEN_ON_THE_NEW_LAWN,
  );

  // The violations: one more is open, and it alone needs a notice.
  await views(page)
    .getByRole("link", { name: "Violations", exact: true })
    .click();
  await expect(page).toHaveURL(at(`${under}/inspections/violations`));
  await expect(marked(page)).toHaveText(["Violations"]);
  const status = main.getByRole("combobox", { name: "Status", exact: true });
  await expect(status.locator("option")).toHaveText([
    "Open",
    "Needs a notice",
    "Notice made",
    "Closed",
    "All",
  ]);
  await expect(status.locator("option:checked")).toHaveText("Open");
  const violations = main.locator("table.inspection-violations tbody tr");
  await expect(violations).toHaveCount(counts.open + 1);
  await expect(
    main
      .getByRole("table", { name: "Violations", exact: true })
      .getByRole("columnheader"),
  ).toHaveText(["Home", "Kind", "First seen", "Last seen", "Notice", "State"]);
  await underStatus(page, "Needs a notice");
  await expect(page).toHaveURL(
    at(`${under}/inspections/violations?status=to_notice`),
  );
  await expect(violations).toHaveCount(1);
  const waiting = violationRow(page, home, "lawn");
  await expect(waiting).toHaveCount(1);
  await expect(waiting.locator(".inspection-violation-street")).toHaveText(
    home.street,
  );
  await expect(waiting.getByRole("cell").nth(1)).toHaveText(KIND_NAME.lawn);
  await expect(waiting.getByRole("cell").nth(2)).toHaveText(
    dayInWords(march.walkedOn),
  );
  await expect(waiting.getByRole("cell").nth(3)).toHaveText(
    dayInWords(march.walkedOn),
  );
  await expect(waiting.getByRole("cell").nth(4)).toHaveText("");
  await expect(waiting.getByRole("cell").nth(5)).toHaveText("Needs a notice");
  await expectNoSidewaysScroll(page, "the violations");

  // Work: one line of this piece, for this association, and its link
  // leads to the violations under that filter.
  await openWork(page);
  const card = violationsThatWait(page);
  await expect(card).toHaveCount(1);
  await expect(card.locator("caption")).toHaveText(
    /^Violations that need a notice\s*1$/,
  );
  await expect(card.locator("tbody tr")).toHaveCount(1);
  const line = card.getByRole("link", {
    name: "1 violation needs a notice",
    exact: true,
  });
  await expect(line).toHaveCount(1);
  await expect(card.locator("tbody tr td").last()).toHaveText(name);
  await line.click();
  await expect(page).toHaveURL(
    at(`${under}/inspections/violations?status=to_notice`),
  );
  await expect(status.locator("option:checked")).toHaveText("Needs a notice");
  await expect(violations).toHaveCount(1);
  await expect(violationRow(page, home, "lawn")).toHaveCount(1);

  // One command was sent, and it was carried out.
  expect(sent).toEqual(["POST /api/commands/record_inspection_finding 200"]);
});

// protects=criterion 23, its second part: a manager opens the violation that needs a notice, reads the draft of its letter under the form's two days, makes the notice, and opens the letter, which is the draft, character by character, and the text the spec writes out for a first notice, from the world's own files; the violation then reads "Notice made" and nothing of this piece waits on Work;
// fails_when=the violation does not open beside the list in the address, with its kind and home as its heading, its state, its rule's section, its one sighting and the picture of that sighting decoded to 800 by 600; the browser's Back does not return to the list as it stood under its filter; the form does not open with the keyboard's place in Notice date, offers Make notice before a draft is shown, does not close on Cancel or once the notice was made, or does not return the keyboard's place to its button; the draft's paragraphs differ by a character from the letter written out here; the page sends anything but one command, or the command is not carried out; the pane does not then hold "Notice 1" with its two days and the link to its letter, or still reads "Needs a notice"; the list under "Needs a notice" still holds the violation; the stored letter or the letter's page differs by a character from the draft, the letter's page lacks the notice's photograph decoded to 800 by 600 or its button Print; or Work still holds a card of this piece;
// no_claim=Chromium only, at 1440 by 960; one notice, the first of a violation with one sighting: a second notice's added sentence, a replaced section and `draft_changed` are the server's tests and the page tests'; the letter on paper is this file's ninth test's.
test("a manager reads the draft of a notice, makes it, and opens a letter that is the draft, character by character", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [, march] = rounds();
  const home = chooseRows().newLawn;
  const rule = ruleOf("lawn");
  const manager = labelOf(managerEmail());
  const wanted = firstNotice(
    "lawn",
    home,
    march.walkedOn,
    SEEN_ON_THE_NEW_LAWN,
  );
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The violation that needs a notice, opened beside the list.
  await page.goto(`${under}/inspections/violations?status=to_notice`);
  const violations = main.locator("table.inspection-violations tbody tr");
  await expect(violations).toHaveCount(1);
  const list = page.url();
  const row = violationRow(page, home, "lawn");
  await row.getByRole("link", { name: home.label, exact: true }).click();
  await expect(page).toHaveURL(
    new RegExp(
      `${under}/inspections/violations/[0-9a-f-]{36}\\?status=to_notice$`,
    ),
  );
  const open = page.url();
  const violationId = /\/violations\/([0-9a-f-]{36})\?/.exec(open)?.[1] ?? "";
  await expect(row).toHaveClass("chosen");
  const pane = paneOf(page);
  await expect(
    pane.getByRole("heading", {
      name: `${KIND_NAME.lawn}, ${home.label}, ${home.street}`,
      exact: true,
      level: 2,
    }),
  ).toBeVisible();
  const state = pane.locator(".inspection-violation-state .pill");
  await expect(state).toHaveText("Needs a notice");
  await expectRuleText(pane, rule);
  const sightings = pane.locator("ol.inspection-sightings > li");
  await expect(sightings).toHaveCount(1);
  await expect(sightings.locator(".inspection-sighting-day")).toHaveText(
    dayInWords(march.walkedOn),
  );
  await expect(
    sightings.locator(".inspection-sighting-observation"),
  ).toHaveText(SEEN_ON_THE_NEW_LAWN);
  await expect(sightings.locator(".inspection-sighting-by")).toHaveText(
    `Recorded by ${manager}`,
  );
  const latest = pane.locator(".inspection-violation-picture img");
  await expectDecoded(latest, "the picture of the latest sighting");
  await expect(latest).toHaveAttribute("alt", pictureOf(home, march.walkedOn));
  await expectDrawnInside(latest, pane, "the latest sighting in its pane");
  await expect(pane.locator("ol.inspection-notices")).toHaveCount(0);
  await expectNoSidewaysScroll(page, "the violations with one open");

  // The browser's Back: the list as it stood, under its filter, with no
  // pane. Forward opens the violation again.
  await page.goBack();
  await expect(page).toHaveURL(list);
  await expect(pane).toHaveCount(0);
  await expect(main.locator("tr.chosen")).toHaveCount(0);
  await expect(violations).toHaveCount(1);
  await expect(
    main
      .getByRole("combobox", { name: "Status", exact: true })
      .locator("option:checked"),
  ).toHaveText("Needs a notice");
  await page.goForward();
  await expect(page).toHaveURL(open);
  await expect(state).toHaveText("Needs a notice");

  // The form behind Make a notice: the keyboard's place is in its first
  // field, nothing can be made while no draft is shown, and Cancel closes
  // it and returns the place to the button.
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
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(opener).toBeFocused();

  // Open again, with the two days: the draft stands under the fields, and
  // is the letter the spec writes out.
  await opener.click();
  await expect(noticeDate).toBeFocused();
  await noticeDate.fill(NOTICE_DATE);
  await form.getByLabel("Put right by", { exact: true }).fill(CURE_BY);
  await expect.poll(() => paragraphsOf(form)).toEqual(wanted);
  const draft = await paragraphsOf(form);
  await expect(make).toBeEnabled();
  await expectNoSidewaysScroll(page, "the notice form with its draft");
  await make.click();

  // The form closes, the keyboard's place is on its button again, and the
  // violation holds its notice.
  await expect(form).toHaveCount(0);
  await expect(opener).toBeFocused();
  expect(sent).toEqual(["POST /api/commands/make_violation_notice 200"]);
  await expect(state).toHaveText("Notice made");
  const notices = pane.locator("ol.inspection-notices > li");
  await expect(notices).toHaveCount(1);
  await expect(notices.locator(".inspection-notice-line")).toHaveText(
    `Notice 1, dated ${dayInWords(NOTICE_DATE)}, to put right by ${dayInWords(CURE_BY)}`,
  );
  // It has left the list of those that need a notice.
  await expect(violations).toHaveCount(0);
  await expect(main.getByText("No violation to show.")).toBeVisible();

  // The letter as it was stored: the draft, character by character.
  const stored = await ask<{ notices: { number: number; letter: string }[] }>(
    page,
    `/api/violations/${violationId}`,
  );
  expect(stored.notices.map((notice) => notice.number)).toEqual([1]);
  expect(stored.notices[0]?.letter).toBe(draft.join("\n\n"));
  expect(stored.notices[0]?.letter).toBe(wanted.join("\n\n"));

  // The letter's own page: the same paragraphs, the notice's photograph
  // under them, and Print.
  await notices.getByRole("link", { name: "Open letter", exact: true }).click();
  await expect(page).toHaveURL(
    at(`${under}/inspections/violations/${violationId}/notices/1`),
  );
  await expect(marked(page)).toHaveText(["Violations"]);
  const letter = main.locator(".inspection-letter");
  await expect.poll(() => paragraphsOf(letter)).toEqual(draft);
  const evidence = letter.locator(".inspection-letter-picture img");
  await expectDecoded(evidence, "the photograph of the letter");
  await expect(evidence).toHaveAttribute(
    "alt",
    pictureOf(home, march.walkedOn),
  );
  await expectDrawnInside(evidence, letter, "the photograph in its letter");
  await expect(
    main.getByRole("button", { name: "Print", exact: true }),
  ).toBeVisible();
  await expectNoSidewaysScroll(page, "a letter");

  // Nothing of this piece waits any more.
  await openWork(page);
  await expect(violationsThatWait(page)).toHaveCount(0);
  expect(sent).toEqual(["POST /api/commands/make_violation_notice 200"]);
});

// protects=criterion 23, its third part: a finding on a home whose condition is still there in March is added to the violation the home has had since February, which then holds two sightings; no second violation is opened and nothing waits for a notice;
// fails_when=the form does not say that the home has an open violation of the kind, first seen on the first round's day, and that the finding is added to it, or does not show the kind's rule, or for trash containers the weekday of the pickup beside the round's; the form does not close and return the keyboard's place to its button; the page sends anything but one command, or the command is not carried out; the finding's link does not lead to a violation of that home and kind with exactly two sightings, February's with the words of the world's file and March's with the words typed here, under the picture of March; a violation stands under "Needs a notice"; the open violations are not one more than the world's file leaves open, or all of them not one more than the file holds; the home has a second row; or Work holds a card of this piece;
// no_claim=Chromium only, at 1440 by 960; one home, the first by label of its kind in the world's file, whose kind for seed 1 is the lawn; a second notice after the second sighting is not made here.
test("a manager records a finding on a condition that is still there, and it is added to the home's violation", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [february, march] = rounds();
  const counts = fileCounts();
  const { home, kind, firstSeen, observation, notices } =
    chooseRows().stillThere;
  expect(firstSeen).toBe(february.walkedOn);
  const rule = ruleOf(kind);
  const manager = labelOf(managerEmail());
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The home's photograph of March, which holds no finding yet.
  await openRound(page, under, march.walkedOn);
  const row = await rowOfHome(page, home.label);
  await expect(row.getByRole("cell").nth(1)).toHaveText("Not read");
  await row.getByRole("link", { name: home.label, exact: true }).click();
  const pane = paneOf(page);
  const picture = pane.locator("img.inspection-picture");
  await expectDecoded(picture, "the photograph of what is still there");
  await expect(picture).toHaveAttribute("alt", pictureOf(home, march.walkedOn));

  // The form says that the home has an open violation of the kind.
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
    `This home has an open violation for this kind, first seen on ${dayInWords(firstSeen)}. The finding is added to it.`,
  );
  if (kind === "trash_containers") {
    await expect(form.locator(".inspection-finding-pickup")).toHaveText(
      `Collected on ${weekdayInWords(rule.pickupWeekday ?? -1)}. This round was walked on a ${weekdayOf(march.walkedOn)}.`,
    );
  } else {
    await expect(form.locator(".inspection-finding-pickup")).toHaveCount(0);
  }
  await form
    .getByRole("textbox", { name: "What is seen", exact: true })
    .fill(SEEN_AGAIN[kind]);
  await form.getByRole("button", { name: "Record", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(opener).toBeFocused();
  expect(sent).toEqual(["POST /api/commands/record_inspection_finding 200"]);

  // The finding leads to the home's violation: two sightings, in the
  // order of their rounds, and the picture of the later one.
  const findings = pane.locator("ul.inspection-findings > li");
  await expect(findings).toHaveCount(1);
  await expect(findings.locator(".inspection-finding-kind")).toHaveText(
    KIND_NAME[kind],
  );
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
  // It had its notice from the world's company, and keeps it.
  await expect(
    violation.locator(".inspection-violation-state .pill"),
  ).toHaveText("Notice made");
  await expect(violation.locator("ol.inspection-notices > li")).toHaveCount(
    notices,
  );
  const sightings = violation.locator("ol.inspection-sightings > li");
  await expect(sightings).toHaveCount(2);
  await expect(sightings.locator(".inspection-sighting-day")).toHaveText([
    dayInWords(february.walkedOn),
    dayInWords(march.walkedOn),
  ]);
  await expect(
    sightings.locator(".inspection-sighting-observation"),
  ).toHaveText([observation, SEEN_AGAIN[kind]]);
  await expect(sightings.nth(1).locator(".inspection-sighting-by")).toHaveText(
    `Recorded by ${manager}`,
  );
  const latest = violation.locator(".inspection-violation-picture img");
  await expectDecoded(latest, "the picture of the second sighting");
  await expect(latest).toHaveAttribute("alt", pictureOf(home, march.walkedOn));

  // No new violation: the home has one row, first seen in February and
  // last seen in March; the open ones are the file's and the one this
  // file opened; and none needs a notice.
  const violations = main.locator("table.inspection-violations tbody tr");
  await expect(violations).toHaveCount(counts.open + 1);
  const own = violations.filter({
    has: page.getByRole("link", { name: home.label, exact: true }),
  });
  await expect(own).toHaveCount(1);
  await expect(own).toHaveClass("chosen");
  await expect(own.getByRole("cell").nth(1)).toHaveText(KIND_NAME[kind]);
  await expect(own.getByRole("cell").nth(2)).toHaveText(
    dayInWords(february.walkedOn),
  );
  await expect(own.getByRole("cell").nth(3)).toHaveText(
    dayInWords(march.walkedOn),
  );
  await expect(own.getByRole("cell").nth(5)).toHaveText("Notice made");
  await underStatus(page, "All");
  await expect(violations).toHaveCount(counts.violations + 1);
  await expect(own).toHaveCount(1);
  await underStatus(page, "Needs a notice");
  await expect(violations).toHaveCount(0);
  await expect(main.getByText("No violation to show.")).toBeVisible();
  await openWork(page);
  await expect(violationsThatWait(page)).toHaveCount(0);
  expect(sent).toEqual(["POST /api/commands/record_inspection_finding 200"]);
});

// protects=criterion 23, its fourth part: a manager closes the violation of a home whose one condition is gone as put right, with the home's photograph of March, after the page has set that picture beside the picture of the last sighting, the two under "Last seen" and "Later"; the violation then reads "Put right", offers nothing more, and stands first among the closed;
// fails_when=the browser's Back does not return from the open violation to the list as it stood; the form does not open with the keyboard's place on its first choice, does not close on Cancel and return the place to its button, or offers a reason beside "Put right" and "Withdrawn"; the list of later photographs is not the one of March; the two pictures are not shown under "Last seen" and "Later", February's first, are not each decoded to 800 by 600, stand one under the other, or are wider than the pane; the page sends anything but one command, or the command is not carried out; the form stays; the violation does not read "Put right" with who closed it and the link to the photograph that shows it, or still offers Make a notice or Close; the open violations are not one fewer; or the closed are not one more than the world's file closes, this one first;
// no_claim=Chromium only, at 1440 by 960, where the pane is wide enough for two pictures side by side; one closing, as put right: a closing as withdrawn, the refusals and a violation with no later photograph are the page tests' and the server's. Once the violation is closed its buttons are gone, so the keyboard's place after the closing is not held here: Cancel's is.
test("a manager closes a violation as put right, with the picture last seen and the later one side by side", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [february, march] = rounds();
  const counts = fileCounts();
  const { home, kind } = chooseRows().putRight;
  const manager = labelOf(managerEmail());
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The open violations: the file's and the one this file opened.
  await page.goto(`${under}/inspections/violations`);
  const violations = main.locator("table.inspection-violations tbody tr");
  await expect(violations).toHaveCount(counts.open + 1);
  const list = page.url();
  const stood = await cellsOf(
    main.getByRole("table", { name: "Violations", exact: true }),
  );
  const row = violationRow(page, home, kind);
  await expect(row).toHaveCount(1);
  await row.getByRole("link", { name: home.label, exact: true }).click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/inspections/violations/[0-9a-f-]{36}$`),
  );
  const open = page.url();
  const pane = paneOf(page);
  await expect(
    pane.getByRole("heading", {
      name: `${KIND_NAME[kind]}, ${home.label}, ${home.street}`,
      exact: true,
      level: 2,
    }),
  ).toBeVisible();
  const state = pane.locator(".inspection-violation-state .pill");
  await expect(state).toHaveText("Notice made");

  // The browser's Back: the list as it stood, row for row, with no pane.
  await page.goBack();
  await expect(page).toHaveURL(list);
  await expect(pane).toHaveCount(0);
  await expect(main.locator("tr.chosen")).toHaveCount(0);
  await expect
    .poll(() =>
      cellsOf(main.getByRole("table", { name: "Violations", exact: true })),
    )
    .toEqual(stood);
  await page.goForward();
  await expect(page).toHaveURL(open);
  await expect(state).toHaveText("Notice made");

  // The form behind Record a closing: the keyboard's place is on its
  // first choice, and Cancel closes it and returns the place to the button.
  const closer = pane.getByRole("button", {
    name: "Record a closing",
    exact: true,
  });
  const form = pane.locator("form.inspection-form");
  await closer.click();
  const putRight = form.getByRole("radio", { name: "Put right", exact: true });
  await expect(putRight).toBeFocused();
  await expect(form.getByRole("radio")).toHaveCount(2);
  await expect(
    form.getByRole("radio", { name: "Withdrawn", exact: true }),
  ).toHaveCount(1);
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(closer).toBeFocused();

  // Open again, as put right: the later photographs of the home are the
  // one of March, and once it is chosen it stands beside the picture last
  // seen.
  await closer.click();
  await expect(putRight).toBeFocused();
  await putRight.check();
  const later = form.getByRole("combobox", {
    name: "Photograph that shows it",
    exact: true,
  });
  await expect(later.locator("option")).toHaveText([
    "Choose a photograph",
    dayInWords(march.walkedOn),
  ]);
  await expect(form.locator(".inspection-compare")).toHaveCount(0);
  await later.selectOption({ label: dayInWords(march.walkedOn) });
  const compared = form.locator(".inspection-compare figure");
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
  await expectDrawnInside(pictures.nth(0), pane, "the picture last seen");
  await expectDrawnInside(pictures.nth(1), pane, "the later picture");
  // Side by side: the first ends where the second begins or before it,
  // and the two begin at one height.
  const [lastSeen, shown] = [
    await pictures.nth(0).boundingBox(),
    await pictures.nth(1).boundingBox(),
  ];
  expect((lastSeen?.x ?? 0) + (lastSeen?.width ?? 0)).toBeLessThanOrEqual(
    (shown?.x ?? 0) + 0.5,
  );
  expect(Math.abs((lastSeen?.y ?? 0) - (shown?.y ?? -100))).toBeLessThanOrEqual(
    1,
  );
  await expectNoSidewaysScroll(page, "the close form with its two pictures");
  await form
    .getByRole("button", { name: "Close violation", exact: true })
    .click();

  // The form closes, and the violation is closed as put right.
  await expect(form).toHaveCount(0);
  expect(sent).toEqual(["POST /api/commands/close_violation 200"]);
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
  // A closed violation offers nothing.
  await expect(pane.getByRole("button")).toHaveCount(0);

  // It has left the open ones, and stands first among the closed: the
  // latest closing first.
  await expect(violations).toHaveCount(counts.open);
  await expect(violationRow(page, home, kind)).toHaveCount(0);
  await underStatus(page, "Closed");
  await expect(violations).toHaveCount(counts.closings + 1);
  const first = violations.first();
  await expect(
    first.getByRole("link", { name: home.label, exact: true }),
  ).toHaveCount(1);
  await expect(first.getByRole("cell").nth(1)).toHaveText(KIND_NAME[kind]);
  await expect(first.getByRole("cell").nth(5)).toHaveText("Put right");
  expect(sent).toEqual(["POST /api/commands/close_violation 200"]);
});

// protects=criterion 23, its fifth part: a manager starts a round for 2025-04-07, takes a picture of February from the image endpoint, whose bytes are the ones the world's file names, adds them as a file to the new round for a home that is clean in both rounds, withdraws that photograph, which is then shown nowhere, and adds the same file for the same home again, which the round then shows once;
// fails_when=the form that starts a round does not open with the keyboard's place in Day walked, close and return the place to its button, or the rounds do not then begin with the new day and no photograph; the image endpoint does not answer the home's picture of February as `image/png` with the SHA-256 and the count of bytes the world's file gives it; the form that adds a photograph does not open with the keyboard's place in Home, does not take the file, does not close or return the place to its button; the round does not then list the home once, with no finding, and its picture decoded to 800 by 600 under the new round's day; the form behind Withdraw does not open with the keyboard's place in Why, say that a withdrawn photograph is not deleted, close on Cancel and return the place to its button; after the withdrawal the pane stays, the address still names the photograph, the round still lists it, or its reading or its image still answers; the same file for the same home is refused or answered with the withdrawn photograph, so that the round lists nothing or the old photograph; the round lists the home twice; the rounds do not show one photograph for the new day; or the page sends anything but the four calls, each carried out;
// no_claim=Chromium only, at 1440 by 960; the file is one the world drew, since no copy takes another from a person; a file that is refused, one over the size and a second press of one form are the page tests' and the server's; what the audit log keeps of the file is the server's test.
test("a manager starts a round, adds a picture of the world to it, withdraws it and adds the same file again, which the round shows once", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [february] = rounds();
  const { home, sha256, byteCount } = chooseRows().clean;
  const manager = labelOf(managerEmail());
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The form behind Start a round: one field, with the keyboard's place.
  const table = await openRounds(page, under);
  await expect(table.locator("tbody tr")).toHaveCount(2);
  const starter = main.getByRole("button", {
    name: "Start a round",
    exact: true,
  });
  const startForm = main.locator("form.inspection-form");
  await starter.click();
  const dayWalked = startForm.getByLabel("Day walked", { exact: true });
  await expect(dayWalked).toBeFocused();
  await dayWalked.fill(NEW_ROUND);
  await startForm.getByRole("button", { name: "Start", exact: true }).click();
  await expect(startForm).toHaveCount(0);
  await expect(starter).toBeFocused();
  await expect(table.locator("tbody tr")).toHaveCount(3);
  expect((await cellsOf(table))[0]).toEqual([dayInWords(NEW_ROUND), "0", "0"]);

  // The home's picture of February, from the image endpoint: the bytes
  // the world's file names.
  await table
    .getByRole("link", { name: dayInWords(february.walkedOn), exact: true })
    .click();
  await expect(
    heading(page, `Round of ${dayInWords(february.walkedOn)}`, 2),
  ).toBeVisible();
  const source = await rowOfHome(page, home.label);
  await source.getByRole("link", { name: home.label, exact: true }).click();
  const drawn = paneOf(page).locator("img.inspection-picture");
  await expectDecoded(drawn, "the home's picture of February");
  const address = (await drawn.getAttribute("src")) ?? "";
  expect(address).toMatch(
    /^\/api\/inspection-photographs\/[0-9a-f-]{36}\/image$/,
  );
  const answer = await page.request.get(address);
  expect(answer.status()).toBe(200);
  expect(answer.headers()["content-type"]).toBe("image/png");
  const bytes = await answer.body();
  expect(bytes.length).toBe(byteCount);
  expect(createHash("sha256").update(bytes).digest("hex")).toBe(sha256);

  // The new round holds nothing yet.
  await views(page).getByRole("link", { name: "Rounds", exact: true }).click();
  await table
    .getByRole("link", { name: dayInWords(NEW_ROUND), exact: true })
    .click();
  await expect(
    heading(page, `Round of ${dayInWords(NEW_ROUND)}`, 2),
  ).toBeVisible();
  await expect(main.getByText("No photograph yet.")).toBeVisible();
  const round = page.url();
  const rows = photographRows(page);

  // The form behind Add a photograph: a home and the file.
  const adder = main.getByRole("button", {
    name: "Add a photograph",
    exact: true,
  });
  const addForm = main.locator("form.inspection-form");
  const file = {
    name: `${home.label}-february.png`,
    mimeType: "image/png",
    buffer: bytes,
  };
  const chosenHome = `${home.label}, ${home.street}`;
  await adder.click();
  const homes = addForm.getByRole("combobox", { name: "Home", exact: true });
  await expect(homes).toBeFocused();
  await homes.selectOption({ label: chosenHome });
  await addForm.locator('input[type="file"]').setInputFiles(file);
  await addForm.getByRole("button", { name: "Add", exact: true }).click();
  await expect(addForm).toHaveCount(0);
  await expect(adder).toBeFocused();

  // The round lists the home once, with no finding.
  await expect(rows).toHaveCount(1);
  const added = await rowOfHome(page, home.label);
  await expect(added.locator(".inspection-street")).toHaveText(home.street);
  await expect(added.getByRole("cell").nth(1)).toHaveText("Not read");
  await added.getByRole("link", { name: home.label, exact: true }).click();
  await expect(page).toHaveURL(/\?photograph=[0-9a-f-]{36}$/);
  const firstId = new URL(page.url()).searchParams.get("photograph") ?? "";
  const pane = paneOf(page);
  const picture = pane.locator("img.inspection-picture");
  await expectDecoded(picture, "the picture, added to the new round");
  await expect(picture).toHaveAttribute("alt", pictureOf(home, NEW_ROUND));
  await expect(
    pane.locator(".inspection-photograph-fact").nth(1),
  ).toContainText(`Added by ${manager} on `);

  // The form behind Withdraw: Cancel closes it and returns the place to
  // the button.
  const withdrawer = pane.getByRole("button", {
    name: "Withdraw",
    exact: true,
  });
  const withdrawForm = pane.locator("form.inspection-form");
  await withdrawer.click();
  const why = withdrawForm.getByRole("textbox", { name: "Why", exact: true });
  await expect(why).toBeFocused();
  await expect(
    withdrawForm.getByText(WITHDRAWN_IS_NOT_DELETED, { exact: true }),
  ).toBeVisible();
  await withdrawForm
    .getByRole("button", { name: "Cancel", exact: true })
    .click();
  await expect(withdrawForm).toHaveCount(0);
  await expect(withdrawer).toBeFocused();

  // Withdrawn: the pane closes, the address names no photograph, and the
  // round lists nothing. The photograph's reading and its image answer
  // 404.
  await withdrawer.click();
  await expect(why).toBeFocused();
  await why.fill(WHY_WITHDRAWN);
  await withdrawForm
    .getByRole("button", { name: "Withdraw photograph", exact: true })
    .click();
  await expect(pane).toHaveCount(0);
  await expect(page).toHaveURL(round);
  await expect(rows).toHaveCount(0);
  await expect(main.getByText("No photograph yet.")).toBeVisible();
  for (const gone of [
    `/api/inspection-photographs/${firstId}`,
    `/api/inspection-photographs/${firstId}/image`,
  ]) {
    expect((await page.request.get(gone)).status(), gone).toBe(404);
  }

  // The same file for the same home again: a new photograph, which the
  // round shows once.
  await adder.click();
  await expect(homes).toBeFocused();
  await homes.selectOption({ label: chosenHome });
  await addForm.locator('input[type="file"]').setInputFiles(file);
  await addForm.getByRole("button", { name: "Add", exact: true }).click();
  await expect(addForm).toHaveCount(0);
  await expect(adder).toBeFocused();
  await expect(rows).toHaveCount(1);
  const again = await rowOfHome(page, home.label);
  await again.getByRole("link", { name: home.label, exact: true }).click();
  await expect(page).toHaveURL(/\?photograph=[0-9a-f-]{36}$/);
  const secondId = new URL(page.url()).searchParams.get("photograph") ?? "";
  expect(secondId).not.toBe(firstId);
  await expectDecoded(picture, "the picture, added again");
  // Under every choice of the filter the round holds it once.
  await main
    .getByRole("combobox", { name: "Show", exact: true })
    .selectOption({ label: "All" });
  await expect(rows).toHaveCount(1);

  // The rounds: the new one holds one photograph and no finding.
  await views(page).getByRole("link", { name: "Rounds", exact: true }).click();
  await expect
    .poll(async () => (await cellsOf(table))[0])
    .toEqual([dayInWords(NEW_ROUND), "1", "0"]);

  expect(sent).toEqual([
    "POST /api/commands/start_inspection_round 200",
    "POST /api/inspection-photographs 200",
    "POST /api/commands/withdraw_inspection_photograph 200",
    "POST /api/inspection-photographs 200",
  ]);
});

// protects=criterion 23, its sixth part: a manager records the vehicles rule line once more as it stands, the same document, the same section and in force, through the form behind Record a rule; the card of the kind then holds the same section's words, recorded by the manager, and the other two cards are as they were;
// fails_when=the three cards do not each hold the kind's name and the section's title, number, heading and text from the world's documents, or Trash containers not the weekday of the world's file; the form does not open with the keyboard's place in Kind, offers a pickup day for vehicles, lists no document or section of the world's, does not hold In force ticked, does not close or return the place to its button; the page sends anything but one command, or the command is not carried out; or the card of Vehicles then reads as withdrawn, holds another section, or is not recorded by the manager;
// no_claim=Chromium only, at 1440 by 960; a line that withdraws a kind, a line for trash containers with its pickup day and the refusals are the page tests' and the server's.
test("a manager records the vehicles rule line again as it stands", async ({
  page,
}) => {
  const sent = watchSent(page);
  const manager = labelOf(managerEmail());
  const vehicles = ruleOf("vehicles");
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  await page.goto(`${under}/inspections`);
  await views(page).getByRole("link", { name: "Rules", exact: true }).click();
  await expect(page).toHaveURL(at(`${under}/inspections/rules`));
  await expect(marked(page)).toHaveText(["Rules"]);

  // The three cards, each with its section's own text.
  const cardOf = (kind: RuleKind) =>
    main.getByRole("region", { name: KIND_NAME[kind], exact: true });
  for (const kind of ["lawn", "trash_containers", "vehicles"] as const) {
    const rule = ruleOf(kind);
    await expectRuleText(cardOf(kind), rule);
    if (rule.pickupWeekday === null) {
      await expect(cardOf(kind).locator(".inspection-rule-pickup")).toHaveCount(
        0,
      );
    } else {
      await expect(cardOf(kind).locator(".inspection-rule-pickup")).toHaveText(
        `Collected on ${weekdayInWords(rule.pickupWeekday)}`,
      );
    }
    await expect(
      cardOf(kind).locator(".inspection-rule-withdrawn"),
    ).toHaveCount(0);
    // The world's company recorded each: no person did.
    await expect(
      cardOf(kind).locator(".inspection-rule-recorded"),
    ).not.toContainText(manager);
  }
  await expectNoSidewaysScroll(page, "the rules");

  // The form behind Record a rule.
  const opener = main.getByRole("button", {
    name: "Record a rule",
    exact: true,
  });
  const form = main.locator("form.inspection-form");
  await opener.click();
  const kind = form.getByRole("combobox", { name: "Kind", exact: true });
  await expect(kind).toBeFocused();
  await kind.selectOption({ label: KIND_NAME.vehicles });
  await form
    .getByRole("combobox", { name: "Document", exact: true })
    .selectOption({ label: vehicles.documentTitle });
  await form
    .getByRole("combobox", { name: "Section", exact: true })
    .selectOption({ label: `${vehicles.number} ${vehicles.heading}` });
  await expect(
    form.getByRole("combobox", { name: "Pickup day", exact: true }),
  ).toHaveCount(0);
  await expect(
    form.getByRole("checkbox", { name: "In force", exact: true }),
  ).toBeChecked();
  await form.getByRole("button", { name: "Record", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(opener).toBeFocused();
  expect(sent).toEqual(["POST /api/commands/record_inspection_rule 200"]);

  // The card of Vehicles: the same section, in force, now recorded by the
  // manager. The other two are as they were.
  await expect(
    cardOf("vehicles").locator(".inspection-rule-recorded"),
  ).toContainText(`Recorded by ${manager} on `);
  await expectRuleText(cardOf("vehicles"), vehicles);
  await expect(
    cardOf("vehicles").locator(".inspection-rule-withdrawn"),
  ).toHaveCount(0);
  for (const other of ["lawn", "trash_containers"] as const) {
    await expectRuleText(cardOf(other), ruleOf(other));
    await expect(
      cardOf(other).locator(".inspection-rule-recorded"),
    ).not.toContainText(manager);
  }
  expect(sent).toEqual(["POST /api/commands/record_inspection_rule 200"]);
});

// protects=criterion 23, its last part, and "What the browser file leaves": the Audit log names each of the nine calls this file made by its phrase, with the command's name under it, as the manager's, carried out, for the association, each with the thing it touched; and the pages show what the file leaves: three rounds, of 1, 100 and 100 photographs with 0, 4 and 12 that hold a finding, twelve open violations, each with a notice, none that needs one, three closed and fifteen in all, and the vehicles line recorded by the manager;
// fails_when=the log's nine newest entries are not this file's nine calls in their order, a phrase or a name under it differs from the seven the spec gives, an entry is not the manager's, not carried out or not the association's; an entry does not name its thing by the kind, the home and the day the spec gives each command; the entry that added the withdrawn photograph, or the withdrawal, links anywhere, or another entry links nowhere; the rounds' table differs from the three rows; the violations under Open, Needs a notice, Notice made, Closed and All are not 12, 0, 12, 3 and 15; a violation that is not closed lacks its notice's number; the card of Vehicles is not the manager's; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960; it reads what a page shows: the withdrawn photograph, the eighteen findings and the sixteen notices are counted by no page, and `scripts/check_prod.sh` and the server's tests count rows; where each entry's link leads is the page tests'. It rests on the six tests before it, and on no other call being made between them.
test("the Audit log names the file's nine calls by the seven commands' phrases, and the pages show what the file leaves", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [february, march] = rounds();
  const counts = fileCounts();
  const chosen = chooseRows();
  const name = association().name;
  const manager = labelOf(managerEmail());
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The seven commands of this piece, each by its phrase.
  expect(new Set(LEFT_IN_THE_LOG.map(([phrase]) => phrase)).size).toBe(7);
  expect(new Set(LEFT_IN_THE_LOG.map(([, command]) => command)).size).toBe(7);

  await page.goto("/audit");
  await expect(heading(page, "Audit log")).toBeVisible();
  const entries = main.locator("table.audit tbody tr");
  await expect(entries).toHaveCount(50);
  const home = (one: { label: string }) => `Home ${one.label}`;
  const between = " · ";
  // What each entry names, the newest first, in the words of a thing: the
  // kind of rule, then the document's title or the home, then the day.
  const things = [
    [KIND_NAME.vehicles, ruleOf("vehicles").documentTitle],
    [home(chosen.clean.home), dayInWords(NEW_ROUND)],
    [home(chosen.clean.home), dayInWords(NEW_ROUND)],
    [home(chosen.clean.home), dayInWords(NEW_ROUND)],
    [dayInWords(NEW_ROUND)],
    [KIND_NAME[chosen.putRight.kind], home(chosen.putRight.home)],
    [
      KIND_NAME[chosen.stillThere.kind],
      home(chosen.stillThere.home),
      dayInWords(march.walkedOn),
    ],
    [KIND_NAME.lawn, home(chosen.newLawn), dayInWords(NOTICE_DATE)],
    [KIND_NAME.lawn, home(chosen.newLawn), dayInWords(march.walkedOn)],
  ].map((parts) => parts.join(between));
  for (const [place, [phrase, command, linked]] of LEFT_IN_THE_LOG.entries()) {
    const entry = entries.nth(place);
    const where = `entry ${place}, ${command}`;
    const cells = entry.getByRole("cell");
    await expect(cells.nth(1), where).toHaveText(actorCell(managerEmail()));
    await expect(entry.locator(".command-phrase"), where).toHaveText(phrase);
    await expect(entry.locator(".command-name"), where).toHaveText(command);
    await expect(cells.nth(3), where).toHaveText(things[place] ?? "");
    await expect(cells.nth(3).getByRole("link"), where).toHaveCount(
      linked ? 1 : 0,
    );
    await expect(cells.nth(4), where).toHaveText("Done");
    await expect(cells.nth(5), where).toHaveText(name);
  }
  // The entry before the nine is none of this file's: no tenth call of a
  // command of this piece was made by the manager. Run alone, the file
  // meets the world's load there, the system's; run with the files before
  // it, a call the manager made in one of them, of another piece.
  const before = entries.nth(LEFT_IN_THE_LOG.length);
  const byTheManager = actorCell(managerEmail()).test(
    ((await before.getByRole("cell").nth(1).textContent()) ?? "").trim(),
  );
  const earlier = (await before.locator(".command-name").textContent()) ?? "";
  expect(
    byTheManager && LEFT_IN_THE_LOG.some(([, command]) => command === earlier),
    `the tenth entry, ${earlier}`,
  ).toBe(false);

  // What the file leaves, as the pages show it. The rounds: the new one,
  // March with the file's two findings and this file's two, and February
  // as it was.
  const table = await openRounds(page, under);
  await expect
    .poll(() => cellsOf(table))
    .toEqual([
      [dayInWords(NEW_ROUND), "1", "0"],
      [
        dayInWords(march.walkedOn),
        String(march.photographs),
        String(march.withFinding + 2),
      ],
      [
        dayInWords(february.walkedOn),
        String(february.photographs),
        String(february.withFinding),
      ],
    ]);
  expect(march.withFinding + 2).toBe(4);

  // The violations: twelve open, each with a notice, none that needs one,
  // three closed, fifteen in all.
  await views(page)
    .getByRole("link", { name: "Violations", exact: true })
    .click();
  const violations = main.locator("table.inspection-violations tbody tr");
  await expect(violations).toHaveCount(counts.open);
  expect(counts.open).toBe(12);
  // Every open one holds the number of its latest notice in its cell.
  const numbers = await texts(
    violations.locator("td:nth-child(5) .day-line:first-child"),
  );
  expect(numbers).toHaveLength(counts.open);
  for (const number of numbers) {
    expect(number).toMatch(/^[12]$/);
  }
  await underStatus(page, "Needs a notice");
  await expect(violations).toHaveCount(0);
  await expect(main.getByText("No violation to show.")).toBeVisible();
  await underStatus(page, "Notice made");
  await expect(violations).toHaveCount(counts.open);
  await underStatus(page, "Closed");
  await expect(violations).toHaveCount(counts.closings + 1);
  expect(counts.closings + 1).toBe(3);
  await underStatus(page, "All");
  await expect(violations).toHaveCount(counts.violations + 1);
  expect(counts.violations + 1).toBe(15);

  // The rules: the line for vehicles is the manager's.
  await views(page).getByRole("link", { name: "Rules", exact: true }).click();
  await expect(
    main
      .getByRole("region", { name: KIND_NAME.vehicles, exact: true })
      .locator(".inspection-rule-recorded"),
  ).toContainText(`Recorded by ${manager} on `);

  // This test sends nothing.
  expect(sent).toEqual([]);
});

/** How a list's table stands in its card: how wide the table is, how
 * wide the card is inside its borders, whether the card scrolls sideways,
 * and how far the pill of the last row's last cell reaches past the card's
 * edge, in pixels, where that cell holds one. Both widths are as the
 * browser lays them out: beside a pane the list is a column of a grid,
 * which is not always a whole number of pixels wide, and `clientWidth`
 * would give the card's width rounded to one. */
function tableInItsCard(page: Page) {
  return page
    .getByRole("main")
    .locator(".inspection-list div.table-card")
    .evaluate((card) => {
      const pill = card.querySelector(
        "tbody tr:last-child td:last-child .pill",
      );
      const past =
        pill === null
          ? 0
          : pill.getBoundingClientRect().right -
            card.getBoundingClientRect().right;
      const drawn = getComputedStyle(card);
      return {
        table: card.querySelector("table")?.getBoundingClientRect().width ?? 0,
        card:
          card.getBoundingClientRect().width -
          Number.parseFloat(drawn.borderLeftWidth) -
          Number.parseFloat(drawn.borderRightWidth),
        scrolls: card.scrollWidth > card.clientWidth,
        pillPastTheEdge: Math.max(0, past),
      };
    });
}

// protects=look rules 13 and 15 on this page, which the spec names for the list of the violations: at 1440 by 960, with a photograph or a violation open beside its list, the list's table stands inside its card, so that what a row holds to weigh the thing, for a violation its notice and its state, is in view without moving the card sideways;
// fails_when=at 1440 by 960 the table of a round's photographs, with one open beside it, or the table of the violations, with one open beside it, is wider than its card, its card scrolls sideways, or the pill of a row's state reaches past the card's edge;
// no_claim=Chromium only; one size of window: at 390 by 844 a table may be wider than its card, which then scrolls, and the page does not move (`zz-small-window.spec.ts`). It sends nothing, and reads the two lists as the tests before it leave them: the violations that are not closed, and February's photographs with a finding.
test("at 1440 by 960 a list's table stays inside its card beside the photograph or the violation that is open", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [february] = rounds();
  const { home, kind } = chooseRows().stillThere;
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const pane = paneOf(page);

  // A round with a photograph open: February's photographs with a
  // finding, whose rows hold the longest words a round's list has.
  await openRound(page, under, february.walkedOn);
  await page
    .getByRole("main")
    .getByRole("combobox", { name: "Show", exact: true })
    .selectOption({ label: "Finding recorded" });
  await expect(photographRows(page)).toHaveCount(february.withFinding);
  const row = await rowOfHome(page, home.label);
  await row.getByRole("link", { name: home.label, exact: true }).click();
  await expectDecoded(
    pane.locator("img.inspection-picture"),
    "February's photograph of the home",
  );
  const round = await tableInItsCard(page);
  console.log(
    `inspections: at 1440 by 960, with a photograph open, the round's table is ${round.table}px wide in a card of ${round.card}px`,
  );
  expect(round.table).toBeLessThanOrEqual(round.card);
  expect(round.scrolls).toBe(false);

  // The violations that are not closed, with one open.
  await page.goto(`${under}/inspections/violations`);
  await violationRow(page, home, kind)
    .getByRole("link", { name: home.label, exact: true })
    .click();
  await expect(
    pane.getByRole("heading", {
      name: `${KIND_NAME[kind]}, ${home.label}, ${home.street}`,
      exact: true,
      level: 2,
    }),
  ).toBeVisible();
  await expectDecoded(
    pane.locator(".inspection-violation-picture img"),
    "the picture of the violation's latest sighting",
  );
  const violations = await tableInItsCard(page);
  console.log(
    `inspections: at 1440 by 960, with a violation open, the violations' table is ${violations.table}px wide in a card of ${violations.card}px, and the last row's pill reaches ${violations.pillPastTheEdge}px past the card's edge`,
  );
  expect(violations.table).toBeLessThanOrEqual(violations.card);
  expect(violations.scrolls).toBe(false);
  expect(violations.pillPastTheEdge).toBe(0);

  expect(sent).toEqual([]);
});

/** What a browser makes of a sheet: how it overflows, and what it is
 * drawn with. `zz-print.spec.ts` reads a packet's cards the same way. */
type SheetStyle = {
  overflowX: string;
  boxShadow: string;
  background: string;
  borderTop: string;
  radius: string;
};

function sheetStyleOf(sheet: Locator): Promise<SheetStyle> {
  return sheet.evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      overflowX: style.overflowX,
      boxShadow: style.boxShadow,
      background: style.backgroundColor,
      borderTop: style.borderTopWidth,
      radius: style.borderTopLeftRadius,
    };
  });
}

// A sheet that is no card: nothing scrolls, and it has no shadow, no
// ground, no border and no corners.
const NO_CARD: SheetStyle = {
  overflowX: "visible",
  boxShadow: "none",
  background: "rgba(0, 0, 0, 0)",
  borderTop: "0px",
  radius: "0px",
};

/** Where `main` begins and how wide it is, how wide the page is, and the
 * width `main` is held to. */
function mainOnThePage(page: Page) {
  return page.getByRole("main").evaluate((main) => {
    const box = main.getBoundingClientRect();
    return {
      left: box.left,
      width: box.width,
      page: document.documentElement.clientWidth,
      held: getComputedStyle(main).maxWidth,
    };
  });
}

/**
 * Every element of the page that is drawn and is neither a part of the
 * letter nor around it, each by its tag and its classes: what a sheet of
 * paper would hold beside the letter. An element is drawn when a browser
 * gives it a box with a width and a height and does not hide it.
 */
function drawnBesideTheLetter(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const letter = document.querySelector(".inspection-letter");
    if (letter === null) {
      return ["no letter"];
    }
    const drawn: string[] = [];
    for (const element of document.body.querySelectorAll("*")) {
      if (letter.contains(element) || element.contains(letter)) {
        continue;
      }
      const box = element.getBoundingClientRect();
      if (
        box.width > 0 &&
        box.height > 0 &&
        getComputedStyle(element).visibility !== "hidden"
      ) {
        const classes = element.getAttribute("class") ?? "";
        drawn.push(
          [element.tagName.toLowerCase(), ...classes.split(/\s+/)]
            .filter((part) => part !== "")
            .join("."),
        );
      }
    }
    return drawn;
  });
}

// protects=criterion 24 of docs/specs/m4-7-1-inspections.md: a letter that is printed to be given to an owner holds the letter and its photograph and nothing else: no navigation, no header of the association, no tabs, no links of the page's views, no title and no button; the letter's words are the ones the screen shows, its photograph is there, and the sheet is no card and as wide as the paper;
// fails_when=under print media, on the page of a letter, the side navigation, the header of the association, the tabs, the `nav` of the page, the page's title or the button Print is shown; any element beside the letter and what stands around it is drawn; a paragraph of the letter is hidden or reads otherwise than on the screen; the photograph is hidden or not decoded to 800 by 600; the sheet keeps its border, its ground, its shadow or its corners; or `main` does not begin at the paper's edge and fill its width; or, on a screen, one of those parts is missing, so that the test would hold nothing;
// no_claim=Chromium only; print is checked by what a browser shows and computes under print media, not on paper: where a page of paper ends is not seen, and whether the photograph is kept whole on one page is the style sheet's test. One letter, of one sighting: the first notice of a violation that no test of this file changes, which `untouched` of `inspections-rows.ts` names from the world's files. It sends nothing.
test("on paper a letter's page shows the letter and its photograph, and nothing else", async ({
  page,
}) => {
  const sent = watchSent(page);
  const { home, kind } = untouched().putRight;
  await signIn(page, managerEmail());
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The first notice of a violation the world's company wrote up, by the
  // violation's row and the link of its notice.
  await page.goto(`${under}/inspections/violations`);
  await violationRow(page, home, kind)
    .getByRole("link", { name: home.label, exact: true })
    .click();
  await paneOf(page)
    .getByRole("link", { name: "Open letter", exact: true })
    .first()
    .click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/inspections/violations/[0-9a-f-]{36}/notices/1$`),
  );
  const letter = main.locator(".inspection-letter");
  const paragraphs = letter.locator(".inspection-letter-text p");
  const picture = letter.locator(".inspection-letter-picture img");
  // The nine paragraphs of a first notice.
  await expect(paragraphs).toHaveCount(9);
  await expectDecoded(picture, "the letter's photograph on a screen");
  const words = await paragraphs.allTextContents();

  // What a screen shows beside the letter, part by part.
  const beside = [
    page.locator("header.app-header"),
    page.locator("section.association-header"),
    page.locator('nav[aria-label="Association"]'),
    main.locator('nav[aria-label="Inspections"]'),
    main.locator("h1"),
    main.getByRole("button", { name: "Print", exact: true }),
  ];
  for (const part of beside) {
    await expect(part).toHaveCount(1);
    await expect(part).toBeVisible();
  }
  // On a screen the sheet is a card, and much is drawn beside it.
  const onScreen = await sheetStyleOf(letter);
  expect(onScreen.boxShadow).not.toBe("none");
  expect(onScreen.borderTop).toBe("1px");
  expect((await drawnBesideTheLetter(page)).length).toBeGreaterThan(10);

  // On paper: none of those parts, no navigation, no heading and no
  // button at all, and nothing drawn beside the letter.
  await page.emulateMedia({ media: "print" });
  for (const part of beside) {
    await expect(part).toBeHidden();
  }
  await expect(page.getByRole("navigation")).toHaveCount(0);
  await expect(page.getByRole("heading")).toHaveCount(0);
  await expect(page.getByRole("button")).toHaveCount(0);
  await expect(page.getByRole("link")).toHaveCount(0);
  expect(await drawnBesideTheLetter(page)).toEqual([]);

  // The letter is there, word for word, and its photograph under it.
  await expect(paragraphs).toHaveCount(9);
  for (let place = 0; place < 9; place += 1) {
    await expect(paragraphs.nth(place)).toBeVisible();
  }
  expect(await paragraphs.allTextContents()).toEqual(words);
  await expect(picture).toBeVisible();
  await expectDecoded(picture, "the letter's photograph on paper");
  const [text, shown] = [
    await letter.locator(".inspection-letter-text").boundingBox(),
    await picture.boundingBox(),
  ];
  expect((text?.y ?? 0) + (text?.height ?? 0)).toBeLessThanOrEqual(
    shown?.y ?? 0,
  );
  // The sheet is no card, and `main` is as wide as the paper.
  expect(await sheetStyleOf(letter)).toEqual(NO_CARD);
  const paper = await mainOnThePage(page);
  expect(paper.held).toBe("none");
  expect(paper.left).toBe(0);
  expect(paper.width).toBe(paper.page);

  // On a screen again, everything is back.
  await page.emulateMedia({ media: "screen" });
  for (const part of beside) {
    await expect(part).toBeVisible();
  }

  expect(sent).toEqual([]);
});

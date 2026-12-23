import { expect, type Locator, type Page, test } from "@playwright/test";

// An association added with its documents, and a rule sheet read and
// confirmed, against the real server
// (docs/specs/m5-1-association-onboarding.md, "The gate").
//
// It runs alone, by `playwright.onboarding.config.ts`, as the last line of
// `make check`, directly after `scripts/check_onboarding.sh`, which leaves
// Quillmere Commons with 82 homes, six documents and nothing read. It reads
// that one, confirms its groups, settles its contradiction and changes a
// value, so that nothing of it waits; then it adds an association of its own
// with two documents, by pasting, and reads those, and a third with one from
// a PDF that Chromium prints of a made-up page. The stand-in answers each
// reading in the request that asks for it: no model is called.
//
// An association, a document and a recorded rule are never deleted, so this
// file passes once for each database `make check` builds. Every name and
// text here is made up.
const ADMIN_EMAIL = "admin@example.com";
const QUILLMERE = "Quillmere Commons";
const OWN = "Larkfen Row Homeowners";
const WIDE = { width: 1440, height: 960 };
const NARROW = { width: 390, height: 844 };

const RULES_TITLE = "Rules of Larkfen Row";
const MARKUP = "<img src=x onerror=alert(1)>";
// The clauses the stand-in knows, under three numbers, and a tag that has to
// stay text.
const RULES_TEXT = `1. Late Fees
The regular assessments are due each month. The board charges a late fee of $25.00 after a grace period of 10 days.
2. Pets
Owners must limit the number of pets kept in a home to 2. ${MARKUP}
3. Fines
The board may impose a fine of $50.00 for a first violation.`;
// Its number is an accident: its text says which section it replaces.
const AMENDMENT_TEXT = `1. Fines
In these Rules, Section 3 is replaced to read: The board may impose a fine of $75.00 for a first violation.`;

test.use({ viewport: WIDE, timezoneId: "UTC" });

async function signIn(page: Page): Promise<void> {
  await page.goto("/signin");
  await page.getByLabel("Email").fill(ADMIN_EMAIL);
  await page.getByLabel("Password").fill(process.env.HA_STAFF_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
}

async function openSheet(page: Page, association: string): Promise<void> {
  await page.goto("/associations");
  await page.getByRole("link", { name: association, exact: true }).click();
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Rule sheet", exact: true })
    .click();
  await expect(page).toHaveURL(/\/rule-sheet$/);
}

/** The page is no wider than the window at either size, and at the small one
 * everything of `part` that can be pressed or filled in is 44px high. */
async function expectFitsBoth(
  page: Page,
  part: Locator,
  where: string,
): Promise<void> {
  for (const size of [WIDE, NARROW]) {
    await page.setViewportSize(size);
    const [document, window] = await page.evaluate(() => [
      globalThis.document.documentElement.scrollWidth,
      globalThis.innerWidth,
    ]);
    expect(document, `${where} at ${size.width}`).toBeLessThanOrEqual(
      window ?? 0,
    );
  }
  const low = await part
    .locator("button, a, select, textarea, summary, input:not([type=checkbox])")
    .evaluateAll((all) =>
      all
        .filter((one) => one.getClientRects().length > 0)
        .map((one) => [
          one.textContent?.slice(0, 40) ?? "",
          one.getBoundingClientRect().height,
        ])
        .filter(([, height]) => Number(height) < 43.5),
    );
  expect(low, where).toEqual([]);
  await page.setViewportSize(WIDE);
}

const sheet = (page: Page) => page.locator(".rule-sheet");
const group = (page: Page, name: string) =>
  page.getByRole("region", { name, exact: true });

/** Confirms one group and waits until the sheet shows it. */
async function confirms(page: Page, name: string): Promise<void> {
  const press = page.getByRole("button", {
    name: `Confirm this group: ${name}`,
    exact: true,
  });
  await press.click();
  await expect(press).toHaveCount(0);
  await expect(
    group(page, name)
      .getByText(/^Confirmed by /)
      .first(),
  ).toBeVisible();
}

// protects=the gate's walk of the rule sheet: the demo's new association is read with one press, what needs a person stands apart from the groups' one press, a contradiction is settled by a person, a changed value is recorded as the person's own and nothing of the sheet waits afterwards, at 1440 by 960 and at 390 by 844;
// fails_when=the reading does not come, a group cannot be confirmed, the contradiction is in a group's press or is not settled, a proposal is left on Work, the page is wider than a window or a target is under 44px;
// no_claim=Chromium only; the stand-in is no model: how well one reads is measured apart.
test("the demo's new association is read, confirmed and settled", async ({
  page,
}) => {
  await signIn(page);
  await openSheet(page, QUILLMERE);
  await expect(
    page.getByText(
      "These are the rules this sheet holds. The documents have more.",
    ),
  ).toBeVisible();
  // Who reads is said before the press, and who read beside the reading.
  await expect(sheet(page)).toContainText("A stand-in reads them.");
  await expectFitsBoth(page, sheet(page), "the sheet before a reading");
  await page
    .getByRole("button", { name: "Read the documents", exact: true })
    .click();

  const person = group(page, "What needs a person");
  await expect(person).toContainText("First fine");
  await expect(sheet(page)).toContainText("Read by a stand-in that knows only");
  // The two stand in the documents' order, and neither is marked.
  await expect(person).toContainText(
    "Declaration 9.1 says a first fine of $25.00. Rules 8 says $50.00.",
  );
  await expect(person).toContainText("Heating and cooling");
  await expect(person).toContainText("Notice of a hearing");
  await expect(person).toContainText("Nothing was found.");
  await expect(person).toContainText(
    "The declaration says 84 homes. 82 are recorded here.",
  );
  // The late fee is the amendment's.
  await expect(group(page, "Money owed")).toContainText("$50.00");
  await expect(group(page, "Money owed")).toContainText(
    "Changed by an amendment",
  );
  await expectFitsBoth(page, sheet(page), "the sheet after a reading");

  await confirms(page, "Money owed");
  await confirms(page, "Pets and leasing");
  await confirms(page, "Fines and approvals");
  await confirms(page, "Who looks after what");

  // The contradiction: a person says which stands, and both sentences stay.
  await person
    .getByRole("button", { name: "This one stands: $50.00", exact: true })
    .click();
  const fines = group(page, "Fines and approvals");
  await expect(fines.getByText(/^Settled by /)).toBeVisible();
  await expect(fines).toContainText("Declaration 9.1");
  await expect(person).not.toContainText("First fine");

  // A value the person changes is recorded with its group, as their own.
  await page
    .getByRole("button", { name: "Change: Quorum", exact: true })
    .click();
  const form = page.getByRole("form", { name: "Quorum", exact: true });
  await form.getByLabel("Value", { exact: true }).fill("30");
  await form
    .getByRole("combobox", { name: "The section it rests on", exact: true })
    .selectOption("None");
  await expectFitsBoth(page, sheet(page), "a rule's form");
  await form.getByRole("button", { name: "Keep this change" }).click();
  const meetings = group(page, "Meetings and the board");
  await expect(meetings).toContainText(
    "You changed this. It is recorded when you confirm the group.",
  );
  await confirms(page, "Meetings and the board");
  await expect(meetings).toContainText("30 percent");
  await expect(meetings.getByText(/^Recorded by /)).toHaveCount(1);

  // Nothing of the sheet waits.
  await expect(
    page.getByRole("button", { name: /^(Confirm this group|Dismiss)/ }),
  ).toHaveCount(0);
  await page.goto("/work");
  await expect(
    page.getByRole("main").getByRole("heading", { name: "Work", level: 1 }),
  ).toBeVisible();
  await expect(
    page.getByRole("main").locator('a[href$="/rule-sheet"]'),
  ).toHaveCount(0);
});

/** Adds an association from the list, and opens its documents. */
async function addsAssociation(page: Page, name: string): Promise<void> {
  await page
    .getByRole("button", { name: "Add an association", exact: true })
    .click();
  const adding = page.locator("form.add-association");
  await expect(adding).toContainText(
    "The kind, the state and the first month cannot be changed later.",
  );
  await adding.getByLabel("Name", { exact: true }).fill(name);
  await adding
    .getByRole("combobox", { name: "Kind", exact: true })
    .selectOption("hoa");
  await adding
    .getByRole("combobox", { name: "State", exact: true })
    .selectOption("OH");
  await adding
    .getByRole("combobox", {
      name: "First month of the fiscal year",
      exact: true,
    })
    .selectOption({ label: "January" });
  await expectFitsBoth(page, adding, "the form of an association");
  await adding
    .getByRole("button", { name: "Add an association", exact: true })
    .click();
  await page.getByRole("link", { name: "Add its documents" }).click();
  await expect(page).toHaveURL(/\/documents$/);
}

/** Opens the form, fills in its first step and asks for the sections. */
async function pastes(
  page: Page,
  given: { kind: string; title: string; amends?: string; text: string },
): Promise<Locator> {
  await page
    .getByRole("button", { name: "Add a document", exact: true })
    .click();
  const form = page.locator(".add-document");
  await form
    .getByRole("combobox", { name: "Kind", exact: true })
    .selectOption(given.kind);
  await form.getByLabel("Title", { exact: true }).fill(given.title);
  await form.getByLabel("Date it takes effect").fill("2026-01-01");
  if (given.amends !== undefined) {
    await form
      .getByRole("combobox", { name: "The document it amends", exact: true })
      .selectOption({ label: given.amends });
  }
  await form.getByLabel("Text", { exact: true }).fill(given.text);
  await expectFitsBoth(page, form, "the form's first step");
  await form
    .getByRole("button", { name: "Show the sections", exact: true })
    .click();
  await expect(form.locator("fieldset").first()).toBeVisible();
  return form;
}

// protects=the gate's walk of the two forms: an admin adds an association and two documents by pasting, an amendment's section with a wrong number cannot be saved until it is given the number its text names and a person ticked it, a pasted tag stays text, and the documents are then read;
// fails_when=a form does not save, the amendment is saved with the number it was pasted with or with its box unticked, a tag becomes an element, the sheet reads the replaced section, or a page is wider than a window;
// no_claim=Chromium only; the forms are off on a hosted copy, which scripts/check_prod.sh holds.
test("an association and its documents are added by pasting, and read", async ({
  page,
}) => {
  await signIn(page);
  await addsAssociation(page, OWN);

  const rules = await pastes(page, {
    kind: "rules",
    title: RULES_TITLE,
    text: RULES_TEXT,
  });
  await expect(rules.locator("fieldset")).toHaveCount(3);
  await expect(rules).toContainText(MARKUP);
  await expect(rules.locator("img")).toHaveCount(0);
  await expect(rules).toContainText(
    "A document cannot be changed or deleted once it is saved.",
  );
  await expectFitsBoth(page, rules, "the sections");
  await rules.getByRole("button", { name: "Save the document" }).click();
  await expect(page).toHaveURL(/\/documents\/[0-9a-f-]{36}$/);

  const amendment = await pastes(page, {
    kind: "amendment",
    title: "First Amendment of Larkfen Row",
    amends: RULES_TITLE,
    text: AMENDMENT_TEXT,
  });
  await expect(amendment).toContainText(
    "Its text names section 3, and its number is 1.",
  );
  const save = amendment.getByRole("button", { name: "Save the document" });
  await expect(save).toBeDisabled();
  await amendment.getByRole("button", { name: "Use 3", exact: true }).click();
  await expect(amendment).toContainText(
    "Would replace section 3, Fines, of the",
  );
  // Its text names that section, and a person still ticks it.
  const box = amendment.getByLabel(
    "This text takes the place of the whole of section 3, Fines",
  );
  await expect(box).not.toBeChecked();
  await expect(save).toBeDisabled();
  await expectFitsBoth(page, amendment, "an amendment's section");
  await box.check();
  await expect(save).toBeEnabled();
  const before = page.url();
  await save.click();
  await expect(page).not.toHaveURL(before);

  await openSheet(page, OWN);
  await expect(sheet(page)).toContainText("No bylaws are recorded.");
  await page
    .getByRole("button", { name: "Read the documents", exact: true })
    .click();
  await expect(group(page, "Money owed")).toContainText("$25.00");
  const fines = group(page, "Fines and approvals");
  await expect(fines).toContainText("$75.00");
  await expect(fines).toContainText("Changed by an amendment");
  await expect(sheet(page)).not.toContainText("$50.00");
  await expect(sheet(page).locator("img")).toHaveCount(0);
  await expectFitsBoth(page, sheet(page), "the sheet of a pasted document");
});

const POND = "Larkfen Pond Homeowners";
const POND_TITLE = "Rules of Larkfen Pond";
const PROSE = [
  "A duck that is found on the pond belongs to nobody, and it is left where it is. Each spring the reeds are cut back by hand, and what is cut is taken away the same week so that the water stays clear for the frogs.",
  "A boat is tied to the post that has its number, and it is taken in before the first frost. Whoever finds a loose boat ties it up and says so at the gate, where a list of the boats hangs beside the lamp and the bell.",
  "The path around the water is swept on Mondays, and leaves are kept in a heap behind the shed. A bench that is broken is moved off the path until somebody has the time to mend it, and a note is left where it stood.",
];
// Three printed pages, each with a footer, a title inside a section and a tag
// that has to stay text.
const POND_PAGES = [
  `<h1>${POND_TITLE}</h1><h2>1. Late Fees</h2><p>The regular assessments are due each month. The board charges a late fee of $25.00 after a grace period of 10 days.</p><p>${PROSE[0]}</p>`,
  `<h2>2. Pets</h2><p>Owners must limit the number of pets kept in a home to 2.</p><h3>Use of the Pond</h3><p>${PROSE[1]} &lt;img src=x onerror=alert(1)&gt;</p>`,
  `<h2>3. Fines</h2><p>The board may impose a fine of $50.00 for a first violation.</p><p>${PROSE[2]}</p>`,
];

/** A PDF as Chromium prints one. */
async function printed(page: Page): Promise<Buffer> {
  const sheet = await page.context().newPage();
  await sheet.setContent(
    POND_PAGES.map(
      (one) => `<section style="break-after: page">${one}</section>`,
    ).join(""),
  );
  const pdf = await sheet.pdf({
    format: "Letter",
    margin: { top: "1in", bottom: "1in", left: "1in", right: "1in" },
    displayHeaderFooter: true,
    headerTemplate: "<span></span>",
    footerTemplate: `<div style="font-size: 9px; margin-left: 1in">${POND_TITLE}, page <span class="pageNumber"></span></div>`,
  });
  await sheet.close();
  return pdf;
}

// protects=the gate's walk of a PDF: one that Chromium prints is chosen in the form, read by the locked process, shown page by page, used without its footer once a person says that they looked, asked about where a line looks like a title, saved, and then read for the sheet;
// fails_when=the file is refused or its words are others, the footer stays in the text, the document can be saved before the title has an answer, a tag becomes an element, or a page is wider than a window or a target lower than 44px;
// no_claim=Chromium's own PDF of a made-up page: nothing is said of one by Word, by a county or by a scanner.
test("a document is added from a PDF, and read", async ({ page }) => {
  await signIn(page);
  await addsAssociation(page, POND);
  await page
    .getByRole("button", { name: "Add a document", exact: true })
    .click();
  const form = page.locator(".add-document");
  await form
    .getByRole("combobox", { name: "Kind", exact: true })
    .selectOption("rules");
  await form.getByLabel("Title", { exact: true }).fill(POND_TITLE);
  await form.getByLabel("Date it takes effect").fill("2026-01-01");
  const choosing = page.waitForEvent("filechooser");
  await form.getByRole("button", { name: "Choose a PDF" }).click();
  await (await choosing).setFiles({
    name: "made-up.pdf",
    mimeType: "application/pdf",
    buffer: await printed(page),
  });

  await expect(form).toContainText("3 pages were read.");
  for (const number of [1, 2, 3]) {
    await expect(form).toContainText(
      `Page ${number}: "${POND_TITLE}, page ${number}"`,
    );
  }
  const use = form.getByRole("button", { name: "Use this text" });
  await expect(use).toBeDisabled();
  await form.getByRole("button", { name: "Every page: 3 pages" }).click();
  await form.getByRole("button", { name: /^Page 2: / }).click();
  await expect(form).toContainText(MARKUP);
  await expect(form).toContainText(`${POND_TITLE}, page 2 left out`);
  await expectFitsBoth(page, form, "what was read of a PDF");
  await form.getByLabel(/^I looked at these pages in the PDF\./).check();
  await use.click();
  const text = form.getByRole("textbox", { name: "Text", exact: true });
  await expect(text).toHaveValue(/1\. Late Fees\nThe regular assessments/);
  await expect(text).not.toHaveValue(/page \d/);

  await form
    .getByRole("button", { name: "Show the sections", exact: true })
    .click();
  await expect(form).toContainText("3 sections");
  await expect(form).toContainText("Begins on page 2.");
  const save = form.getByRole("button", { name: "Save the document" });
  await expect(save).toBeDisabled();
  await expectFitsBoth(page, form, "a line that looks like a title");
  await form
    .getByRole("region", { name: '"Use of the Pond" looks like a title.' })
    .getByRole("button", { name: "It is part of the text" })
    .click();
  await expect(save).toBeEnabled();
  await expect(form.locator("img")).toHaveCount(0);
  await save.click();
  await expect(page).toHaveURL(/\/documents\/[0-9a-f-]{36}$/);

  await openSheet(page, POND);
  await page
    .getByRole("button", { name: "Read the documents", exact: true })
    .click();
  await expect(group(page, "Money owed")).toContainText("$25.00");
  await expect(group(page, "Fines and approvals")).toContainText("$50.00");
});

import { readFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { labelPattern } from "./zz-names-file";

// The synthetic company at full scale for seed 1, after
// scripts/check_month_close.sh has closed January and February of
// `assoc-001` and scripts/check_lender_questionnaire.sh has taken in two
// questionnaires dated 2025-03-10 from "Larkmoor Home Loans" and drafted
// them with the stand-in model, which calls nothing: the one for the first
// home of `assoc-001` became a draft as of February 2025, and the one for
// `assoc-002`, which has no closed month, stayed new. The test finalizes
// that draft and takes in a third questionnaire, so it passes once for each
// database `make check` builds.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
const MANAGER_EMAIL = "manager1@example.com";
const LENDER = "Larkmoor Home Loans";
// A lender of this test's own, so that its row is told from the other two.
const NEW_LENDER = "Harbor Light Mortgage";
// The columns of the list that are read.
const QUESTIONS_COLUMN = 4;
const STATUS_COLUMN = 5;

// What the draft holds for that home as of 2025-02-28, which the spec
// states from the world's files apart from the product
// (docs/specs/m4-6-lender-questionnaire.md, "What the founder should see"):
// the reserve balance, the homes more than 60 days behind, the homes an
// owner lives in, which is to be confirmed, and what the home owes. Nothing
// given says whether the association is a party to a suit.
const DRAFTED: { label: string; value: string | null }[] = [
  { label: "Supported", value: "831682.94" },
  { label: "Supported", value: "0" },
  { label: "Needs confirmation", value: "229" },
  { label: "Supported", value: "0.00" },
  { label: "Not found", value: null },
];
const CHANGED = {
  label: "Needs confirmation",
  answer: "None known to management.",
  value: "no",
};

type World = { associations: { key: string; name: string }[] };

/** The name of `assoc-001`. */
function associationName(): string {
  const world: World = JSON.parse(
    readFileSync(`${WORLD_DIR}/world.json`, "utf8"),
  );
  const association = world.associations.find(
    (entry) => entry.key === ASSOCIATION_KEY,
  );
  expect(association, "assoc-001 is in world.json").toBeTruthy();
  return association?.name ?? "";
}

/** The five things of the page that are not printed: the list, the button
 * that opens the form, the link "Close" of the pane, the Print button, and
 * the element of the return-by day and the lender's contact, which stands
 * outside the answer sheet (docs/specs/w1-when-it-is-due.md). */
function notPrinted(page: Page): Locator[] {
  return [
    page.locator(".questionnaire-table"),
    page.getByRole("button", { name: "Add questionnaire", exact: true }),
    page
      .locator(".questionnaire-detail")
      .getByRole("link", { name: "Close", exact: true }),
    page.getByRole("button", { name: "Print", exact: true }),
    page.locator(".questionnaire-detail dl.questionnaire-return"),
  ];
}

// protects=a manager finalizes a drafted questionnaire in a real browser;
// fails_when=any step of A6-25 fails;
// no_claim=Chromium only; the stand-in model.
test("a manager finalizes a drafted questionnaire and takes another in", async ({
  page,
}) => {
  expect(process.env.HA_STAFF_PASSWORD, "HA_STAFF_PASSWORD").toBeTruthy();
  const association = associationName();
  const posted: string[] = [];
  page.on("request", (request) => {
    const command = /\/api\/commands\/([a-z_]+)$/.exec(request.url());
    if (request.method() === "POST" && command) {
      posted.push(command[1] ?? "");
    }
  });

  // As the manager: open "Lender questionnaires".
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(process.env.HA_STAFF_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
  // The side navigation's link: the associations page has no line of
  // links of its own.
  await page
    .getByRole("navigation", { name: "Main", exact: true })
    .getByRole("link", { name: "Lender questionnaires", exact: true })
    .click();
  await expect(page).toHaveURL(/\/questionnaires$/);
  await expect(
    page.getByRole("heading", { name: "Lender questionnaires" }),
  ).toBeVisible();

  // Two are listed, one Drafted and one New, each with five questions.
  const rows = page.locator(".questionnaire-table tbody tr");
  await expect(rows).toHaveCount(2);
  await expect(page.getByRole("button", { name: "Load more" })).toHaveCount(0);
  const statuses = rows.locator(`td:nth-child(${STATUS_COLUMN + 1})`);
  await expect(statuses.filter({ hasText: /^To decide$/ })).toHaveCount(1);
  await expect(statuses.filter({ hasText: /^New$/ })).toHaveCount(1);
  await expect(
    rows.locator(`td:nth-child(${QUESTIONS_COLUMN + 1})`),
  ).toHaveText(["5", "5"]);

  // Open the drafted one, which is the one of `assoc-001`.
  const drafted = rows.filter({
    has: page.getByRole("cell", { name: "To decide", exact: true }),
  });
  await expect(
    drafted.getByRole("cell", { name: association, exact: true }),
  ).toBeVisible();
  await drafted.getByRole("link", { name: LENDER }).click();
  await expect(page).toHaveURL(/\/questionnaires\/[0-9a-f-]{36}$/);
  const detail = page.locator(".questionnaire-detail");
  await expect(detail.getByRole("heading", { name: LENDER })).toBeVisible();
  const field = (term: string) =>
    detail.locator("dt", { hasText: new RegExp(`^${term}$`) }).locator("+ dd");
  await expect(field("Association")).toHaveText(association);
  await expect(field("Received")).toHaveText("Mar 10, 2025");
  await expect(field("Status")).toHaveText("To decide");

  // Five questions, each with its label and its value, and the month the
  // figures are of.
  const answers = detail.locator(".answer");
  await expect(answers).toHaveCount(5);
  await expect(
    detail.getByText("Figures as of Feb 28, 2025", { exact: true }),
  ).toBeVisible();
  for (const [index, expected] of DRAFTED.entries()) {
    const answer = answers.nth(index);
    await expect(answer.locator(".question")).toContainText(`${index + 1}. `);
    await expect(answer.locator(".answer-label")).toHaveText(expected.label);
    if (expected.value === null) {
      await expect(answer.locator(".value")).toHaveCount(0);
      await expect(answer.locator(".answer-sources li")).toHaveCount(0);
    } else {
      await expect(answer.locator(".value")).toHaveText(expected.value);
      // The figure it rests on, with the same value.
      await expect(answer.locator(".figure-value")).toHaveText(expected.value);
    }
  }
  await expect(answers.nth(4).locator(".question")).toHaveText(
    "5. Is the association a party to any pending litigation?",
  );
  await expect(
    detail.getByRole("button", { name: "Finalize as drafted" }),
  ).toBeVisible();

  // Change the litigation question's label, answer and value, and
  // finalize with changes.
  const litigation = answers.nth(4);
  await litigation.getByRole("button", { name: "Change" }).click();
  await litigation.getByLabel("Label").selectOption({ label: CHANGED.label });
  await litigation.getByLabel("Answer").fill(CHANGED.answer);
  await litigation.getByLabel("Value").fill(CHANGED.value);
  await expect(
    detail.getByRole("button", { name: "Finalize as drafted" }),
  ).toHaveCount(0);
  await detail.getByRole("button", { name: "Finalize with changes" }).click();

  // The status is Finalized, beside the list and in it; the changed answer
  // shows, the others are as they were, and no button is left but "Print".
  await expect(field("Status")).toHaveText("Finalized");
  await expect(detail.getByRole("alert")).toHaveCount(0);
  await expect(
    detail.getByText(
      new RegExp(
        `^Finalized [A-Z][a-z]{2} \\d{1,2}, \\d{4} by ${labelPattern(MANAGER_EMAIL)}$`,
      ),
    ),
  ).toBeVisible();
  const sheet = detail.locator(".answer-sheet");
  const sheetAnswers = sheet.locator(".answer");
  await expect(sheetAnswers).toHaveCount(5);
  await expect(sheetAnswers.nth(4).locator(".answer-label")).toHaveText(
    CHANGED.label,
  );
  await expect(sheetAnswers.nth(4).locator(".answer-sentence")).toHaveText(
    CHANGED.answer,
  );
  await expect(sheetAnswers.nth(4).locator(".value")).toHaveText(CHANGED.value);
  for (const [index, expected] of DRAFTED.slice(0, 4).entries()) {
    const answer = sheetAnswers.nth(index);
    await expect(answer.locator(".answer-label")).toHaveText(expected.label);
    await expect(answer.locator(".value")).toHaveText(expected.value ?? "");
  }
  await expect(
    sheet.getByText("Figures as of Feb 28, 2025", { exact: true }),
  ).toBeVisible();
  // Beside the sheet: "Print", and for this manager the button that
  // records that the sheet was sent
  // (docs/specs/r1-who-checked-and-what-was-sent.md). It is not pressed
  // here.
  await expect(detail.getByRole("button")).toHaveText([
    "Print",
    "Record that it was sent",
  ]);
  await expect(detail.locator("select, textarea, input")).toHaveCount(0);
  // The list holds what is not finished: the finalized questionnaire has
  // left it, and the new one is left.
  await expect(rows).toHaveCount(1);
  await expect(statuses.filter({ hasText: /^New$/ })).toHaveCount(1);
  await expect(statuses.filter({ hasText: /^To decide$/ })).toHaveCount(0);
  // Under "All" it is a row of the list again, and reads Finalized. The
  // test goes on under "All".
  await page.getByLabel("Status").selectOption({ label: "All" });
  await expect(rows).toHaveCount(2);
  await expect(statuses.filter({ hasText: /^Finalized$/ })).toHaveCount(1);
  await expect(statuses.filter({ hasText: /^To decide$/ })).toHaveCount(0);
  expect(posted).toEqual(["finalize_lender_questionnaire", "reject_proposal"]);

  // On paper the list, the button that opens the form, the link "Close",
  // the Print button and the element of the return-by day and the contact
  // are not, and the five answers are, none cut from its question. The
  // finalized questionnaire has neither a day nor a contact: the element
  // says so on the screen, and is on no paper.
  for (const part of notPrinted(page)) {
    await expect(part).toBeVisible();
  }
  await page.emulateMedia({ media: "print" });
  for (const part of notPrinted(page)) {
    await expect(part).toBeHidden();
  }
  await expect(sheetAnswers).toHaveCount(5);
  for (const answer of await sheetAnswers.all()) {
    await expect(answer).toBeVisible();
    expect(
      await answer.evaluate((element) => getComputedStyle(element).breakInside),
    ).toBe("avoid");
  }
  await expect(
    sheetAnswers.nth(4).getByText(CHANGED.answer, { exact: true }),
  ).toBeVisible();
  await page.emulateMedia({ media: "screen" });
  for (const part of notPrinted(page)) {
    await expect(part).toBeVisible();
  }

  // Take in a new questionnaire for `assoc-001` with three lines, one of
  // them empty: it is listed with two questions and the status New. The
  // form waits behind its button, which opens it with the keyboard's place
  // in its first field.
  const form = page.locator(".questionnaire-form");
  await expect(form).toHaveCount(0);
  await page
    .getByRole("button", { name: "Add questionnaire", exact: true })
    .click();
  await expect(form).toBeVisible();
  // A select's label is read with its options, and an association's name
  // can hold "Home": each select is found by how its label starts.
  const select = (name: string) =>
    form
      .locator("label")
      .filter({ hasText: new RegExp(`^${name}`) })
      .locator("select");
  await select("Association").selectOption({ label: association });
  const home = select("Home");
  await expect(home).toBeEnabled();
  // The first home after "Choose a home".
  await expect(home.locator("option").nth(1)).toBeAttached();
  await home.selectOption({ index: 1 });
  await form.getByLabel("Lender").fill(NEW_LENDER);
  await form.getByLabel("Received").fill("2025-03-12");
  // The four that are optional: the day the lender asks for the answers
  // by, and a made-up contact. The world the later browser files read
  // gets its one questionnaire with a return-by day here.
  await form.getByLabel("Return by").fill("2025-03-28");
  await form.getByLabel("Contact name").fill("Ines Calloway");
  await form.getByLabel("Contact email").fill("ines.calloway@example.com");
  await form.getByLabel("Contact phone").fill("555-0163");
  await form
    .getByLabel("Questions, one per line")
    .fill(
      "How many units are in the project?\n\nIs the association a party to any pending litigation?",
    );
  await form.getByRole("button", { name: "Add questionnaire" }).click();

  await expect(rows).toHaveCount(3);
  const taken = rows.filter({
    has: page.getByRole("cell", { name: NEW_LENDER, exact: true }),
  });
  await expect(taken).toHaveCount(1);
  await expect(taken.locator("td").nth(QUESTIONS_COLUMN)).toHaveText("2");
  await expect(taken.locator("td").nth(STATUS_COLUMN)).toHaveText("New");
  await expect(
    taken.getByRole("cell", { name: association, exact: true }),
  ).toBeVisible();
  // The form is closed.
  await expect(form).toHaveCount(0);
  // It is shown beside the list, with its two questions and no draft.
  await expect(detail.getByRole("heading", { name: NEW_LENDER })).toBeVisible();
  await expect(field("Status")).toHaveText("New");
  await expect(detail.locator(".question")).toHaveText([
    "1. How many units are in the project?",
    "2. Is the association a party to any pending litigation?",
  ]);
  await expect(
    detail.getByText("Not drafted yet.", { exact: true }),
  ).toBeVisible();
  // Its return-by day, in words, with the one mark after it, and its
  // contact as text, each part found by its own text. No clock is set
  // here: the mark is of Mar 28, 2025, the day typed above, which is past
  // on every day this file can run.
  await expect(field("Return by")).toContainText("Mar 28, 2025");
  await expect(field("Return by").locator(".pill")).toHaveText(["Overdue"]);
  const contact = field("Lender's contact");
  await expect(
    contact.getByText("Ines Calloway", { exact: true }),
  ).toBeVisible();
  await expect(
    contact.getByText("ines.calloway@example.com", { exact: true }),
  ).toBeVisible();
  await expect(contact.getByText("555-0163", { exact: true })).toBeVisible();
  expect(posted).toEqual([
    "finalize_lender_questionnaire",
    "reject_proposal",
    "receive_lender_questionnaire",
  ]);
});

import { mkdirSync, rmSync, statSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { labelOf } from "./zz-names-file";
import { associationName, associationPath } from "./zz-staff";

// A reserve plan from the empty form to the printed page
// (docs/specs/f1-reserve-fund-planner.md, "The gate"), against the real
// server: `assoc-001`, whose books scripts/check_month_close.sh has closed
// through February 2025, so that the plan's first row is the rest of a year.
//
// It stands last in its folder, by its name, and so runs after every file
// here that counts the Audit log's entries. It leaves one plan and one
// audit entry. A plan is never changed or deleted, so it passes once for
// each database `make check` builds.
//
// The expected figures are worked out by hand, from the spec's "The rest of
// a year" and from what is typed here, and not from the product.
const MANAGER_EMAIL = "manager1@example.com";
const WIDE = { width: 1440, height: 960 };
const NARROW = { width: 390, height: 844 };

const LOOK_DIR = "/repo/var/look";
const THE_FORM = "132-reserve-plan-form";
const THE_PLAN = "133-reserve-plan-saved";
// In the order they are taken.
const NAMES = [THE_FORM, THE_PLAN];
const taken: string[] = [];

const PLAN_NAME = "The drive in 2027";
const THING = "Paving the drive";
const RATE = "Interest the bank pays in a year, percent";

test.use({ viewport: WIDE });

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

/** The rows of a table, each as the texts of its cells. */
async function rowsOf(table: Locator): Promise<string[][]> {
  return table
    .locator("tr")
    .evaluateAll((rows) =>
      rows.map((row) =>
        Array.from(row.children).map((cell) => cell.textContent ?? ""),
      ),
    );
}

async function signIn(page: Page): Promise<void> {
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(process.env.HA_STAFF_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
}

// protects=a manager makes a reserve plan from the ledger's own start, is told what is wrong without losing what was typed, sets the three options beside it, saves it, opens it at its own address, prints it alone and finds it in the Audit log;
// fails_when=the first row of the rest of 2025 does not end with 1,078,038.98; a rate opens filled in; the refusal is not beside its field or empties one; an option's figures are not those worked out by hand; the form at 390 by 844 is wider than the window or holds a field or a button under 44px; the saved plan reads otherwise than the result; paper lacks the association's name, shows the list, the form, the navigation or a button, or cuts a table; or the log does not name the plan and lead to it;
// no_claim=Chromium only; what one home pays, and the least that does it, are held by the server's tests, with a plan the development database does not hold; print is read from the styles a browser computes under print media; how the pages look is judged by eye from the two photographs.
test("a manager makes a reserve plan, saves it, prints it and finds it in the log", async ({
  page,
}) => {
  await signIn(page);
  const under = await associationPath(page);
  await page.goto(`${under}/reserve-plan`);
  const main = page.getByRole("main");
  await expect(main.getByText("No reserve plan is saved.")).toBeVisible();
  await main.getByRole("button", { name: "Make a plan" }).click();

  // Where the fund stands: the ledger's own figure for the end of February.
  await expect(
    main.getByLabel("The closed month it starts from"),
  ).toBeFocused();
  await expect(
    main.getByText(
      /^On February 28, 2025 the reserve fund held \$831,682\.94:/,
    ),
  ).toBeVisible();
  await expect(
    main.getByText(/In 2025 the books show \$47,192\.00 billed for reserves/),
  ).toBeVisible();
  for (const name of [
    "Yearly change in it, percent",
    RATE,
    "Yearly rise in costs, percent",
  ]) {
    await expect(main.getByLabel(name), name).toHaveValue("");
  }

  await main.getByLabel("The last year to show").selectOption("2032");
  const thing = main.getByRole("group", { name: "Thing 1", exact: true });
  await thing.getByLabel("What", { exact: true }).fill(THING);
  await thing.getByLabel("Cost", { exact: true }).fill("100,000");
  await thing.getByLabel("In dollars of").fill("2025");
  await thing.getByLabel("Year", { exact: true }).fill("2027");
  await main.getByLabel("Yearly change in it, percent").fill("0");
  await main.getByLabel(RATE).fill("1.5");
  await main.getByLabel("Yearly rise in costs, percent").fill("0");

  // A refusal of the server's: less for the whole year than its books hold
  // as billed. It stands beside the field, and nothing typed is lost.
  const contribution = main.getByLabel("Billed for reserves in a whole year");
  await contribution.fill("40,000");
  await main.getByRole("button", { name: "Work it out" }).click();
  await expect(
    main.getByText(
      "More than that is billed for reserves this year already: $47,192.00.",
    ),
  ).toBeVisible();
  await expect(contribution).toBeFocused();
  await expect(contribution).toHaveValue("40,000");
  await expect(main.getByLabel(RATE)).toHaveValue("1.5");

  // The budget's own figure, by a press.
  await expect(
    main.getByText("The 2025 budget gives $283,152.00."),
  ).toBeVisible();
  await main.getByRole("button", { name: "Use this" }).click();
  await expect(contribution).toHaveValue("283,152.00");

  // The three options, each with an amount that is typed.
  await main.getByLabel("Raise dues", { exact: true }).check();
  await main.getByLabel("The first year of the raise").selectOption("2026");
  await main
    .getByRole("group", { name: "How much" })
    .getByLabel("An amount")
    .check();
  await main.getByLabel("The raise in a whole year").fill("12,000");
  await main.getByLabel("A special assessment", { exact: true }).check();
  await main
    .getByLabel("The year of the special assessment")
    .selectOption("2026");
  await main
    .getByRole("group", { name: "How much" })
    .last()
    .getByLabel("The least that does it")
    .check();
  await main.getByLabel("Wait", { exact: true }).check();
  await main.getByLabel("The year to wait until").selectOption("2029");
  await main.getByLabel("What waiting adds to the cost").fill("1,000");

  // The form on a telephone, before it is sent.
  await page.setViewportSize(NARROW);
  await expectFits(page, "the form at 390 by 844");
  const low = await page
    .locator(
      ".plan-form button, .plan-save button, .plan-make select, .plan-make input[type=text], .plan-make .plan-pick",
    )
    .evaluateAll((fields) =>
      fields
        .filter((field) => field.getBoundingClientRect().height < 43.5)
        .map((field) => field.id || field.textContent),
    );
  expect(low, "fields and buttons under 44px").toEqual([]);
  await photograph(page, THE_FORM);
  await page.setViewportSize(WIDE);

  await main.getByRole("button", { name: "Work it out" }).click();
  const years = main.getByRole("table", { name: "Year by year" });
  await expect(years).toBeVisible();
  // 831,682.94 + 10,396.04 + 235,960.00.
  expect((await rowsOf(years))[1]?.slice(0, 2)).toEqual([
    "Rest of 2025",
    "1,078,038.98",
  ]);
  const about = main.getByRole("table", {
    name: "How the plan as it is comes about",
  });
  expect((await rowsOf(about))[1]).toEqual([
    "Rest of 2025",
    "831,682.94",
    "10,396.04",
    "235,960.00",
    "\u2013",
    "1,078,038.98",
    "831,682.94",
  ]);
  // 2026: 1,078,038.98 + 16,170.58 + 283,152.00.
  const answer = main.locator(".plan-answer");
  await expect(answer).toContainText(`Can the fund pay for ${THING} in 2027?`);
  await expect(answer.locator("p.plan-first")).toContainText(
    "On these assumptions, yes, from what the fund holds when 2027 opens.",
  );
  await expect(answer).toContainText(
    "The fund opens 2027 with $1,377,361.56, the work of that year comes to $100,000.00",
  );
  const asks = main.getByRole("table", { name: "What each asks" });
  expect((await rowsOf(asks))[0]?.slice(1)).toEqual([
    "Raise dues from 2026",
    "A special assessment in 2026",
    "Wait until 2029",
  ]);
  expect((await rowsOf(asks))[4]).toEqual([
    `${THING} costs`,
    "$100,000.00",
    "$100,000.00",
    "$101,000.00, which is $1,000.00 more",
  ]);
  // No year is below zero, so the least is nothing.
  await expect(main).toContainText(
    "Nothing more is needed to stay at or above zero.",
  );
  const result = await main.locator(".plan-answer").textContent();
  const resultYears = await rowsOf(years);

  // Saved under a name, and open at its own address.
  const save = main.getByRole("button", { name: "Save this plan" });
  await expect(save).toBeDisabled();
  await main.getByLabel("Name of the plan").fill(PLAN_NAME);
  await save.click();
  await expect(page).toHaveURL(/\/reserve-plan\/[0-9a-f-]{36}$/);
  const address = new URL(page.url()).pathname;
  await expect(
    main.getByRole("heading", { level: 2, name: PLAN_NAME }),
  ).toBeVisible();
  await expect(
    main.getByText("Version 1. From the end of February 2025."),
  ).toBeVisible();
  expect(await main.locator(".plan-answer").textContent()).toBe(result);
  expect(await rowsOf(years)).toEqual(resultYears);
  await expect(main).toContainText(`Saved by ${labelOf(MANAGER_EMAIL)} on `);
  await expect(main).toContainText("No year of this plan is closed yet.");
  const plans = main.getByRole("table", { name: "Reserve plans" });
  await expect(plans.locator("tbody tr")).toHaveCount(1);
  await expect(plans.getByRole("link")).toHaveAttribute("aria-current", "page");
  await expectFits(page, "the plan at 1440 by 960");
  await photograph(page, THE_PLAN);
  await page.setViewportSize(NARROW);
  await expectFits(page, "the plan at 390 by 844");
  await page.setViewportSize(WIDE);

  // On paper: the plan alone, under the association's name, and no table
  // cut off.
  await page.emulateMedia({ media: "print" });
  await expect(years).toBeVisible();
  await expect(
    page.locator("section.association-header").getByRole("heading", {
      name: associationName(),
      exact: true,
      level: 2,
    }),
  ).toBeVisible();
  await expect(
    main.getByRole("heading", { level: 2, name: PLAN_NAME }),
  ).toBeVisible();
  await expect(plans).toBeHidden();
  await expect(main.locator("button:visible")).toHaveCount(0);
  await expect(page.locator("header.app-header")).toBeHidden();
  await expect(page.locator('nav[aria-label="Association"]')).toBeHidden();
  // The width of a letter page less its margins, in CSS pixels.
  await page.setViewportSize({ width: 720, height: 960 });
  await expectFits(page, "the plan on paper");
  expect((await page.pdf({ format: "Letter" })).byteLength).toBeGreaterThan(0);
  await page.emulateMedia({ media: null });
  await page.setViewportSize(WIDE);

  // The Audit log names the plan and leads to it.
  await page.goto("/audit");
  const entry = main.locator("table.audit tbody tr").first();
  await expect(entry.locator(".command-phrase")).toHaveText(
    "Saved a reserve plan",
  );
  const link = entry.getByRole("link", { name: PLAN_NAME });
  await expect(link).toHaveText(`${PLAN_NAME} · February 2025 · version 1`);
  await expect(link).toHaveAttribute("href", address);

  expect(taken).toEqual(NAMES);
});

import { mkdirSync, rmSync, statSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { associationPath, signInAsAdmin } from "../e2e/zz-staff";
import { chooseVendor } from "../e2e/zz-vendor-choice";
import {
  needingAttention,
  standingOn,
  vendorsByName,
} from "../e2e/zz-vendor-records-file";

// What insurance a vendor must carry, and the amounts on its certificate
// (docs/specs/v3-insurance-required.md, "The demo and the gate"), against
// the real server.
//
// It runs alone, by `playwright.insurance.config.ts`, directly before the
// inbox's file. An admin sets what is required, and a vendor in good
// standing with a bill of `assoc-001` waiting is given a certificate for
// half of it, and then one for all of it.
//
// The vendor is read from the Bills page at that moment: the first by name
// with a bill that waits and no mark. It is neither the world's first vendor
// by key nor the one with no tax form, which the inbox's file reads next.
//
// A certificate is never changed or deleted, and a requirement is only ever
// followed by another, so this file passes once for each database
// `make check` builds. It leaves the requirement, which marks nobody since
// the world's certificates hold no amounts, and two certificates of one
// vendor, whose standing is after it what it was before.
//
// The company, the association and the vendors are the world's files'. The
// amounts, the insurer and the policy numbers are made up for this file.
const WIDE = { width: 1440, height: 960 };
const NARROW = { width: 390, height: 844 };
const EACH = "1,000,000.00";
const TOTAL = "2,000,000.00";
const HALF_EACH = "500,000.00";
const HALF_TOTAL = "1,000,000.00";
// Begun on every day this file can run, and ending years after.
const FIRST_DAY = "2026-06-01";
const LAST_DAY = "2031-06-01";
const BELOW = "Insurance below what is required";

const LOOK_DIR = "/repo/var/look";
const THE_REQUIREMENT = "130-insurance-required";
const THE_VENDOR = "131-vendor-insurance-below";
const NAMES = [THE_REQUIREMENT, THE_VENDOR];
const taken: string[] = [];

test.use({ viewport: WIDE, timezoneId: "America/Los_Angeles" });

/** The one <h1> of the page. */
function heading(page: Page, text: string): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name: text, exact: true, level: 1 });
}

/** Nothing moves sideways: the document is no wider than the window. */
async function expectFits(page: Page, where: string): Promise<void> {
  const [document, window] = await page.evaluate(() => [
    globalThis.document.documentElement.scrollWidth,
    globalThis.innerWidth,
  ]);
  expect(document, where).toBeLessThanOrEqual(window ?? 0);
}

/** The form as it stands fits a telephone, and everything in it that is
 * pressed or typed in is 44 px high or more: a box and its words are pressed
 * together. The window is left at the wide size. */
async function expectFitsATelephone(
  page: Page,
  form: Locator,
  where: string,
): Promise<void> {
  await page.setViewportSize(NARROW);
  await expectFits(page, `${where} at 390 by 844`);
  const targets = form.locator(
    'button, textarea, input:not([type="radio"]):not([type="checkbox"]), label.insurance-tick',
  );
  expect(await targets.count(), where).toBeGreaterThan(3);
  for (const target of await targets.all()) {
    const box = await target.boundingBox();
    const words = await target.evaluate(
      (element) => element.closest("label")?.textContent ?? element.textContent,
    );
    expect(box?.height ?? 0, `${where}: ${words}`).toBeGreaterThanOrEqual(44);
    expect(box?.x ?? -1, `${where}: ${words}`).toBeGreaterThanOrEqual(0);
    expect(
      (box?.x ?? 0) + (box?.width ?? 0),
      `${where}: ${words}`,
    ).toBeLessThanOrEqual(NARROW.width);
  }
  await page.setViewportSize(WIDE);
  await expectFits(page, `${where} at 1440 by 960`);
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

/** Every row of the association's Bills page whose bill waits. */
async function waitingRows(page: Page, under: string): Promise<Locator> {
  await page.goto(`${under}/bills`);
  await expect(heading(page, "Bills")).toBeVisible();
  const rows = page.locator("table.bills tbody tr");
  await expect(rows.first()).toBeVisible();
  const more = page.getByRole("button", { name: "Load more", exact: true });
  while ((await more.count()) > 0) {
    const shown = await rows.count();
    await more.click();
    await expect(rows).not.toHaveCount(shown);
  }
  return rows.filter({
    has: page.locator(".pill", { hasText: /^To (approve|pay)$/ }),
  });
}

/** Those rows of one vendor, by the address its name leads to. */
function rowsOf(page: Page, rows: Locator, address: string): Locator {
  return rows.filter({ has: page.locator(`a.row-link[href="${address}"]`) });
}

/** The cell of a row that holds its vendor. */
function vendorCell(page: Page, row: Locator): Locator {
  return row.locator("td").filter({ has: page.locator("a.row-link") });
}

/** Records a certificate of general liability on the vendor's page, and
 * waits until the page says so. */
async function records(
  page: Page,
  certificate: { name: string; policy: string; each: string; total: string },
  beforeSending?: (form: Locator) => Promise<void>,
): Promise<void> {
  const card = page.locator("div.insurance-card");
  await card
    .getByRole("button", { name: "Record a certificate", exact: true })
    .click();
  const form = card.locator("form.record-form");
  await expect(form.getByLabel("Insured name")).toHaveValue("");
  await form.getByLabel("Insured name").fill(certificate.name);
  await form.getByRole("checkbox", { name: "General liability" }).check();
  const cover = form.getByRole("group", { name: "General liability" });
  await cover.getByLabel("Carrier").fill("Alderwick Casualty Mutual");
  await cover.getByLabel("Policy number").fill(certificate.policy);
  await cover.getByLabel("First day").fill(FIRST_DAY);
  await cover.getByLabel("Last day").fill(LAST_DAY);
  await cover
    .getByLabel("Amount for each occurrence (optional)")
    .fill(certificate.each);
  await cover.getByLabel("Amount in total (optional)").fill(certificate.total);
  await beforeSending?.(form);
  await form
    .getByRole("button", { name: "Record certificate", exact: true })
    .click();
  await expect(card.getByText("Certificate recorded.")).toBeVisible();
  await expect(form).toHaveCount(0);
}

// protects=the gate of docs/specs/v3-insurance-required.md, in a real browser: an admin sets what insurance is required and reads it back as a sentence with the counts of the world's 122 vendors, none of which has an amount recorded and none of which is marked; a certificate for half of it marks its vendor on its page, on the list and on its bills that wait, and says what is short; and one for all of it takes the mark away everywhere, so that every standing is left as it was found; both forms fit a telephone;
// fails_when=the company requires something before this file; a sentence, a count or a line differs from the spec's; no vendor of the Bills page has a bill that waits and no mark, or the one taken is the world's first by key or has no tax form; the mark is missing from one of the three places after the first certificate or stands on one after the second; a vendor that was marked before is not after, or the other way round; a press sends another command than its own; or at 390 by 844 a form is wider than the window or something pressed in it is lower than 44 px;
// no_claim=Chromium only; one vendor, one association and one kind of cover. A cover that has not begun, both kinds in one call, a refusal and who is offered a button are the pages' own tests, and the rule of a standing is the server's.
test("an admin sets what is required, and a certificate below it marks its vendor until one that is enough is recorded", async ({
  page,
}) => {
  expect(process.env.HA_STAFF_PASSWORD, "HA_STAFF_PASSWORD").toBeTruthy();
  const posted: string[] = [];
  page.on("request", (request) => {
    const command = /\/api\/commands\/([a-z_]+)$/.exec(request.url());
    if (request.method() === "POST" && command) {
      posted.push(command[1] ?? "");
    }
  });
  await signInAsAdmin(page);
  const under = await associationPath(page);

  // Who needs attention today, as the world's files and the list have it.
  const today = await page.evaluate(() => {
    const now = new Date();
    const two = (part: number) => String(part).padStart(2, "0");
    return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
  });
  const marked = needingAttention(today).map((vendor) => [
    vendor.name,
    vendor.words,
  ]);
  const listed = page.locator("table.vendors tbody tr");
  const listedMarks = async () => {
    await page.goto("/vendors?show=attention");
    await expect(listed.first()).toBeVisible();
    return listed.evaluateAll((rows) =>
      rows.map((row) =>
        [0, 2].map((place) => row.children[place]?.textContent ?? ""),
      ),
    );
  };
  expect(await listedMarks()).toEqual(marked);

  // The card above the table, before anything is required.
  await page.goto("/vendors");
  await expect(heading(page, "Vendors")).toBeVisible();
  const card = page.locator("section.insurance-required");
  await expect(
    card.getByText(
      "No insurance requirement is set. No vendor is held to an amount.",
    ),
    "nothing is required yet: this file passes once for each database",
  ).toBeVisible();
  await card
    .getByRole("button", { name: "Set what is required", exact: true })
    .click();
  await card
    .getByRole("radio", { name: "A certificate from every vendor" })
    .check();
  await card
    .getByLabel("Least amount for each occurrence (optional)")
    .fill(EACH);
  await card.getByLabel("Least amount in total (optional)").fill(TOTAL);
  await expectFitsATelephone(
    page,
    card.locator("form.insurance-form"),
    "the form of what is required",
  );
  await card
    .getByRole("button", { name: "Set what is required", exact: true })
    .click();
  await expect(
    card.getByText(
      `Every vendor must have general liability insurance of at least $${EACH} for each occurrence and $${TOTAL} in total.`,
    ),
  ).toBeVisible();
  await expect(card.getByText(/^Set by .+ on [A-Z][a-z]{2} \d/)).toBeVisible();
  const every = vendorsByName().length;
  expect(every).toBe(122);
  const counts = (enough: number, below: number) =>
    card.getByText(
      `Of ${every} active vendors: ${enough} with enough, ${below} below, 0 with none on file, ${every - enough - below} with an amount not recorded.`,
    );
  await expect(counts(0, 0)).toBeVisible();
  await expect(
    card.getByText(
      "This counts amounts alone, and not whether the cover is in force.",
    ),
  ).toBeVisible();
  await expect(
    card.getByRole("button", { name: "Change", exact: true }),
  ).toBeVisible();
  await photograph(page, THE_REQUIREMENT);
  // No certificate of the world holds an amount, so nobody is marked by it.
  expect(await listedMarks()).toEqual(marked);

  // The first vendor by name with a bill that waits and no mark, of those
  // the inbox's file does not read.
  const kept = [
    vendorsByName().find((one) => one.key === chooseVendor().firstVendorByKey)
      ?.name,
    needingAttention(today).find((one) => one.state === "no_tax_form")?.name,
  ];
  const before = await waitingRows(page, under);
  const found = await before.evaluateAll((rows) =>
    rows.map((row) => {
      const link = row.querySelector("a.row-link");
      return {
        name: link?.textContent ?? "",
        address: link?.getAttribute("href") ?? "",
        mark: link?.parentElement?.querySelector(".pill")?.textContent ?? null,
      };
    }),
  );
  const vendor = found
    .filter((one) => one.mark === null && !kept.includes(one.name))
    .sort((left, right) => (left.name < right.name ? -1 : 1))[0];
  expect(vendor, "a vendor in good standing with a bill waiting").toBeDefined();
  const { name, address } = vendor as NonNullable<typeof vendor>;
  expect(address).toMatch(/^\/vendors\/[0-9a-f-]{36}$/);
  const key = vendorsByName().find((one) => one.name === name)?.key ?? "";
  expect(standingOn(key, today)).toBe("good");
  const bills = await rowsOf(page, before, address).count();

  // A certificate for half of what is required.
  await page.goto(address);
  await expect(heading(page, name)).toBeVisible();
  await expect(page.locator("p.vendor-status")).toHaveText("In good standing");
  const cover = page.locator("div.insurance-card");
  await expect(
    cover.getByText(
      `The amount for each occurrence is not recorded. $${EACH} is required.`,
    ),
  ).toBeVisible();
  await records(
    page,
    {
      name,
      policy: "DEMO-GL-900001",
      each: HALF_EACH,
      total: HALF_TOTAL,
    },
    (form) =>
      expectFitsATelephone(page, form, "the form that records a certificate"),
  );
  await expect(page.locator("p.vendor-status .pill")).toHaveText([BELOW]);
  await expect(page.locator("p.vendor-status .pill")).toHaveClass("pill amber");
  await expect(cover.locator("tr.insurance-lines p")).toHaveText([
    `$${HALF_EACH} for each occurrence. $${EACH} is required.`,
    `$${HALF_TOTAL} in total. $${TOTAL} is required.`,
  ]);
  await expectFits(page, "the vendor's page with a certificate that is short");
  await photograph(page, THE_VENDOR);

  // The list, its counts, and every bill of the vendor that waits.
  expect(await listedMarks()).toEqual(
    [...marked, [name, BELOW]].sort(([left], [right]) =>
      (left ?? "") < (right ?? "") ? -1 : 1,
    ),
  );
  await expect(counts(0, 1)).toBeVisible();
  const short = rowsOf(page, await waitingRows(page, under), address);
  await expect(short).toHaveCount(bills);
  for (const row of await short.all()) {
    await expect(vendorCell(page, row)).toHaveText(`${name} ${BELOW}`);
    await expect(vendorCell(page, row).locator(".pill")).toHaveClass(
      "pill amber",
    );
  }

  // A second certificate, for all of it: the mark is gone everywhere.
  await page.goto(address);
  await expect(page.locator("p.vendor-status .pill")).toHaveText([BELOW]);
  await records(page, {
    name,
    policy: "DEMO-GL-900002",
    each: EACH,
    total: TOTAL,
  });
  await expect(page.locator("p.vendor-status")).toHaveText("In good standing");
  await expect(page.locator("p.vendor-status .pill")).toHaveCount(0);
  await expect(cover.locator("tr.insurance-lines")).toHaveCount(0);
  expect(await listedMarks()).toEqual(marked);
  await expect(counts(1, 0)).toBeVisible();
  const enough = rowsOf(page, await waitingRows(page, under), address);
  await expect(enough).toHaveCount(bills);
  for (const row of await enough.all()) {
    await expect(vendorCell(page, row)).toHaveText(name);
  }

  expect(posted).toEqual([
    "set_liability_requirement",
    "record_insurance_certificate",
    "record_insurance_certificate",
  ]);
});

// The photographs a run wrote are the two named above.
test("the run took the two photographs it names", () => {
  expect(taken).toEqual(NAMES);
});

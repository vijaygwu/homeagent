import { mkdirSync, statSync } from "node:fs";
import { expect, type Page, test } from "@playwright/test";
import { answerPortal, BALANCE_SENTENCE, HOME_HEADING } from "./zz-portal-mock";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";

// Photographs of the look (docs/specs/d1-look-of-the-screens.md, D1-13):
// seventeen screens at 1440 by 960, written to var/look/ at the top of the
// repository, over what is there. The look is judged by eye from them; no
// test compares pictures. Of a screen this file checks no more than that
// it shows its heading. Its name puts it after the files that change the
// world, so that there is a packet and an approved email to photograph,
// and it issues no command.
const LOOK_DIR = "/repo/var/look";

// The photographs, in the order they are taken. The numbers 15 to 18, 21
// and 22 belong to pieces that are not merged yet.
const NAMES = [
  "01-sign-in",
  "02-associations",
  "03-trial-balance",
  "04-bills",
  "05-bank",
  "06-statements",
  "07-packets",
  "08-packet",
  "09-owners",
  "10-documents",
  "11-document",
  "12-audit-log",
  "13-invoice-inbox",
  "14-owner-home",
  "19-questionnaires",
  "20-questionnaire",
  "23-drafted-reports",
];

// The photographs this run has taken, by name.
const taken: string[] = [];

test.use({ viewport: { width: 1440, height: 960 } });

/** Photograph the window as it is, into var/look/ under `name`. */
async function photograph(page: Page, name: string) {
  mkdirSync(LOOK_DIR, { recursive: true });
  await page.screenshot({ path: `${LOOK_DIR}/${name}.png` });
  taken.push(name);
}

// protects=the founder can look at the staff's sign-in as it is drawn;
// fails_when=the page does not show its heading, or the photograph cannot be written;
// no_claim=how the page looks is judged by eye, not here.
test("photographs the staff's sign-in", async ({ page }) => {
  await page.goto("/signin");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await photograph(page, "01-sign-in");
});

// protects=the founder can look at every screen of the staff app as it is drawn, with the world's data in it;
// fails_when=a screen does not show its heading, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only, at one size of window; a page longer than the window is photographed from its top.
test("photographs the twelve screens of the staff app", async ({ page }) => {
  const made = watchRequests(page);
  const name = associationName();
  expect(name).toBeTruthy();
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });

  // Signed in as the admin: the associations.
  await signInAsAdmin(page);
  await expect(heading("Associations")).toBeVisible();
  const under = await associationPath(page);
  await photograph(page, "02-associations");

  // The pages of `assoc-001`, each at its own address.
  await page.goto(`${under}/trial-balance`);
  await expect(heading("Trial balance")).toBeVisible();
  await page.getByRole("table").first().waitFor();
  await photograph(page, "03-trial-balance");

  await page.goto(`${under}/bills`);
  await expect(heading("Bills")).toBeVisible();
  await page.locator("tbody tr").first().waitFor();
  await photograph(page, "04-bills");

  await page.goto(`${under}/bank`);
  await expect(heading("Bank reconciliation")).toBeVisible();
  await page.getByRole("table").first().waitFor();
  await photograph(page, "05-bank");

  await page.goto(`${under}/statements`);
  await expect(heading("Statements")).toBeVisible();
  await page.getByRole("table").first().waitFor();
  await photograph(page, "06-statements");

  await page.goto(`${under}/board-packets`);
  await expect(heading("Board packets")).toBeVisible();
  const packets = page.getByRole("table", { name: "Board packets" });
  await packets.waitFor();
  await photograph(page, "07-packets");

  // The packet of the list's first row: its heading is the association's
  // name, as the packet saved it.
  await packets.locator("tbody tr").first().getByRole("link").click();
  await expect(page).toHaveURL(/\/board-packets\/[0-9a-f-]{36}$/);
  await expect(heading(name)).toBeVisible();
  await photograph(page, "08-packet");

  await page.goto(`${under}/owners`);
  await expect(heading("Owners")).toBeVisible();
  await page.locator("tbody tr").first().waitFor();
  await photograph(page, "09-owners");

  await page.goto(`${under}/documents`);
  await expect(heading("Documents")).toBeVisible();
  const list = page.getByRole("navigation", { name: "Documents" });
  await list.getByRole("link").first().waitFor();
  await page.locator("article h3").waitFor();
  await photograph(page, "10-documents");

  // The document of the list's first row.
  await list.getByRole("link").first().click();
  await expect(page).toHaveURL(/\/documents\/[0-9a-f-]{36}$/);
  await expect(heading("Documents")).toBeVisible();
  await page.locator("article h3").waitFor();
  await photograph(page, "11-document");

  await page.goto("/audit");
  await expect(heading("Audit log")).toBeVisible();
  await page.locator("tbody tr").first().waitFor();
  await photograph(page, "12-audit-log");

  // The invoice inbox, with the email whose status is Approved open, so
  // that the agent's coding shows.
  await page.goto("/invoices");
  await expect(heading("Invoice inbox")).toBeVisible();
  await page
    .locator(".emails tbody tr")
    .filter({ has: page.getByRole("cell", { name: "Approved", exact: true }) })
    .first()
    .getByRole("button")
    .click();
  await heading("Coding", 3).waitFor();
  await page.locator("dl.coding").waitFor();
  await photograph(page, "13-invoice-inbox");

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=the founder can look at an owner's home as it is drawn;
// fails_when=the page does not show its heading, or the photograph cannot be written;
// no_claim=every request to /api/portal/ is answered by the test with made-up values: no owner signs in; how the page looks is judged by eye, not here.
test("photographs an owner's home", async ({ page }) => {
  await answerPortal(page);
  await page.goto("/portal");
  await expect(
    page.getByRole("heading", { name: HOME_HEADING, exact: true }),
  ).toBeVisible();
  await page.getByText(BALANCE_SENTENCE, { exact: true }).waitFor();
  await page.getByText("Balance brought forward").waitFor();
  await photograph(page, "14-owner-home");
});

// protects=the founder can look at the lender questionnaires as they are drawn: the list with the form under it, and a questionnaire that is open beside it;
// fails_when=a screen does not show its heading, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only, at one size of window; the questionnaire that is open is the one lender-questionnaire.spec.ts finalized, so a draft that waits is not photographed.
test("photographs the lender questionnaires", async ({ page }) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);

  await page.goto("/questionnaires");
  await expect(
    page.getByRole("heading", {
      name: "Lender questionnaires",
      exact: true,
      level: 1,
    }),
  ).toBeVisible();
  const rows = page.locator(".questionnaire-table tbody tr");
  await rows.first().waitFor();
  await page.getByLabel("Questions, one per line").waitFor();
  await photograph(page, "19-questionnaires");

  // The questionnaire whose status is Finalized, open beside the list.
  await rows
    .filter({ has: page.getByRole("cell", { name: "Finalized", exact: true }) })
    .first()
    .getByRole("link")
    .click();
  await expect(page).toHaveURL(/\/questionnaires\/[0-9a-f-]{36}$/);
  await page.locator(".answer-sheet .answer").first().waitFor();
  await photograph(page, "20-questionnaire");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=the founder can look at the drafted reports of an association as they are drawn: a card for the month, with its pill, its statements and what each rests on;
// fails_when=the screen does not show its heading or a statement, the photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how the screen looks is judged by eye, not here; Chromium only, at one size of window; the draft is the one board-report.spec.ts made a packet from with a changed report, so a draft that waits, with its three ways on, is not photographed.
test("photographs the drafted reports", async ({ page }) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);

  await page.goto(`${under}/board-packets/reports`);
  await expect(
    page.getByRole("heading", {
      name: "Drafted reports",
      exact: true,
      level: 1,
    }),
  ).toBeVisible();
  await page.locator(".report-draft .report-statement").first().waitFor();
  await photograph(page, "23-drafted-reports");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=a run leaves every photograph of the list, so that none the founder looks at is an older run's;
// fails_when=a photograph was not taken in this run, was taken out of order or twice, or its file is missing or empty;
// no_claim=what a photograph shows is not looked at.
test("leaves every photograph of the list in var/look", () => {
  expect(taken).toEqual(NAMES);
  for (const name of NAMES) {
    expect(statSync(`${LOOK_DIR}/${name}.png`).size, name).toBeGreaterThan(0);
  }
});

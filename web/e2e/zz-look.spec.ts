import { mkdirSync, readFileSync } from "node:fs";
import { expect, type Page, test } from "@playwright/test";
import { answerPortal, BALANCE_SENTENCE, HOME_HEADING } from "./zz-portal-mock";

// Photographs of the look (docs/specs/d1-look-of-the-screens.md, D1-13):
// fourteen screens at 1440 by 960, written to var/look/ at the top of the
// repository, over what is there. The look is judged by eye from them; no
// test compares pictures. This file checks no more than that each screen
// shows its heading. Its name puts it after the files that change the
// world, so that there is a packet and an approved email to photograph,
// and it issues no command.
const ADMIN_EMAIL = "admin@example.com";
const WORLD_FILE = "/repo/var/world/seed-1-full/world.json";
const ASSOCIATION_KEY = "assoc-001";
const LOOK_DIR = "/repo/var/look";

test.use({ viewport: { width: 1440, height: 960 } });

function associationName(): string {
  const world = JSON.parse(readFileSync(WORLD_FILE, "utf8"));
  const association = world.associations.find(
    (entry: { key: string }) => entry.key === ASSOCIATION_KEY,
  );
  return association.name;
}

/** Photograph the window as it is, into var/look/ under `name`. */
async function photograph(page: Page, name: string) {
  mkdirSync(LOOK_DIR, { recursive: true });
  await page.screenshot({ path: `${LOOK_DIR}/${name}.png` });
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
// fails_when=a screen does not show its heading, or a photograph cannot be written;
// no_claim=how a screen looks is judged by eye, not here; Chromium only, at one size of window.
test("photographs the twelve screens of the staff app", async ({ page }) => {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  const name = associationName();
  expect(name).toBeTruthy();
  const posted: string[] = [];
  page.on("request", (request) => {
    if (request.method() !== "GET") {
      posted.push(`${request.method()} ${new URL(request.url()).pathname}`);
    }
  });
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });

  // Signed in as the admin: the associations.
  await page.goto("/signin");
  await page.getByLabel("Email").fill(ADMIN_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
  await expect(heading("Associations")).toBeVisible();
  const row = page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
  await row.waitFor();
  await photograph(page, "02-associations");

  // The pages of `assoc-001`, each at its own address.
  const first = await row
    .getByRole("link", { name: "Trial balance" })
    .getAttribute("href");
  const under = (first ?? "").replace(/\/trial-balance$/, "");
  expect(under).toMatch(/^\/associations\/[0-9a-f-]{36}$/);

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
  expect(posted).toEqual(["POST /api/auth/login"]);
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

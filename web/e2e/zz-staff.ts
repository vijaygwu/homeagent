// What the browser tests of the look share: signing in as the admin of the
// synthetic company, and the address of `assoc-001`'s pages. Sign-in is the
// one request these tests make that is not a GET; none issues a command.
import { readFileSync } from "node:fs";
import { expect, type Page } from "@playwright/test";

const ADMIN_EMAIL = "admin@example.com";
const WORLD_FILE = "/repo/var/world/seed-1-full/world.json";
const ASSOCIATION_KEY = "assoc-001";

/** The name of `assoc-001`, from the world file the loader loaded. */
export function associationName(): string {
  const world = JSON.parse(readFileSync(WORLD_FILE, "utf8"));
  const association = world.associations.find(
    (entry: { key: string }) => entry.key === ASSOCIATION_KEY,
  );
  return association.name;
}

/** Sign in as the admin; the page is then the associations. */
export async function signInAsAdmin(page: Page): Promise<void> {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  await page.goto("/signin");
  await page.getByLabel("Email").fill(ADMIN_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
}

/**
 * The address every page of `assoc-001` is under, `/associations/<id>`,
 * read from the row of the associations page that holds its name.
 */
export async function associationPath(page: Page): Promise<string> {
  const row = page.locator("tbody tr").filter({
    has: page.getByRole("cell", { name: associationName(), exact: true }),
  });
  await expect(row).toHaveCount(1);
  // The name is the row's link into the association: to its trial
  // balance, or to the tab a person came from.
  const first = await row
    .getByRole("link", { name: associationName(), exact: true })
    .getAttribute("href");
  const under = (first ?? "").replace(/\/[a-z-]+$/, "");
  expect(under).toMatch(/^\/associations\/[0-9a-f-]{36}$/);
  return under;
}

/** Every request a page makes that is not a GET, as "METHOD /path". */
export function watchRequests(page: Page): string[] {
  const made: string[] = [];
  page.on("request", (request) => {
    if (request.method() !== "GET") {
      made.push(`${request.method()} ${new URL(request.url()).pathname}`);
    }
  });
  return made;
}

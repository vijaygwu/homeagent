import { expect, test } from "@playwright/test";

// The synthetic company at full scale for seed 1, as loaded by
// scripts/check_full_world.sh: 50 associations, and far more than 100 audit
// entries.
const ADMIN_EMAIL = "admin@example.com";
const ASSOCIATIONS = 50;
const AUDIT_PAGE = 50;

// protects=a person can sign in, browse and sign out in a real browser against real commits;
// fails_when=any step in C3-11 fails;
// no_claim=Chromium only; one admin user.
test("an admin signs in, browses and signs out", async ({ page }) => {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();

  // Sign in as the admin.
  await page.goto("/signin");
  await page.getByLabel("Email").fill(ADMIN_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();

  // The associations page shows all 50 on its first page.
  await expect(page).toHaveURL(/\/associations$/);
  await expect(
    page.getByRole("heading", { name: "Associations" }),
  ).toBeVisible();
  const rows = page.locator("tbody tr");
  const loadMore = page.getByRole("button", { name: "Load more" });
  await expect(rows).toHaveCount(ASSOCIATIONS);
  // Exactly 50: there is no further page to load.
  await expect(loadMore).toHaveCount(0);

  // The audit log shows one page, and "Load more" adds a second.
  await page
    .getByRole("navigation", { name: "Main", exact: true })
    .getByRole("link", { name: "Audit log", exact: true })
    .click();
  await expect(page).toHaveURL(/\/audit$/);
  await expect(page.getByRole("heading", { name: "Audit log" })).toBeVisible();
  await expect(
    page.getByRole("columnheader", { name: "Command" }),
  ).toBeVisible();
  await expect(rows).toHaveCount(AUDIT_PAGE);
  await loadMore.click();
  await expect(rows).toHaveCount(2 * AUDIT_PAGE);

  // Signing out lands on the sign-in page.
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/signin$/);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();

  // The session is gone: a fresh load of a signed-in page redirects.
  await page.goto("/associations");
  await expect(page).toHaveURL(/\/signin$/);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

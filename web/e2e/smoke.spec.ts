import { expect, test } from "@playwright/test";

// The synthetic company at full scale for seed 1, as loaded by
// scripts/check_full_world.sh: 50 associations, and far more than 100 audit
// entries. The production stack holds the whole demo, whose last step adds an
// association (docs/specs/m5-1-association-onboarding.md): there
// scripts/check_prod.sh says how many there are.
const ADMIN_EMAIL = "admin@example.com";
const ASSOCIATIONS_GIVEN = process.env.E2E_ASSOCIATIONS ?? "50";
const ASSOCIATIONS = Number(ASSOCIATIONS_GIVEN);
const AUDIT_PAGE = 50;

// The association whose homes the world's company walked
// (docs/specs/m4-7-1-inspections.md): `assoc-001` of the world for seed 1,
// by the name the pinned world gives it. This file runs against the
// production stack too, on a checkout that may hold no file of the world,
// so the name is written here and read from none.
const WALKED = "Taylor Homeowners Association";
// A picture the world draws, as a browser decodes it.
const PICTURE = { width: 800, height: 600 };
// What a round says where this copy takes no photograph in.
const UPLOADS_OFF = "Photographs cannot be added or withdrawn on this copy.";

// protects=a person can sign in, browse and sign out in a real browser against real commits;
// fails_when=any step in C3-11 fails;
// no_claim=Chromium only; one admin user.
test("an admin signs in, browses and signs out", async ({ page }) => {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  // An empty one would read as none, and an empty list would then pass.
  expect(ASSOCIATIONS_GIVEN, "E2E_ASSOCIATIONS must be a count").toMatch(
    /^[1-9][0-9]*$/,
  );

  // Sign in as the admin.
  await page.goto("/signin");
  await page.getByLabel("Email").fill(ADMIN_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();

  // The associations page shows them all on one page.
  await expect(page).toHaveURL(/\/associations$/);
  await expect(
    page.getByRole("heading", { name: "Associations" }),
  ).toBeVisible();
  const rows = page.locator("tbody tr");
  const loadMore = page.getByRole("button", { name: "Load more" });
  await expect(rows).toHaveCount(ASSOCIATIONS);
  // Exactly so many: there is no further page to load.
  await expect(loadMore).toHaveCount(0);

  // The audit log shows one page, and "Load more" adds a second.
  await page
    .getByRole("navigation", { name: "Main", exact: true })
    .getByRole("link", { name: "Audit log", exact: true })
    .click();
  await expect(page).toHaveURL(/\/audit$/);
  await expect(page.getByRole("heading", { name: "Audit log" })).toBeVisible();
  await expect(
    page.getByRole("columnheader", { name: "Action" }),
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

// protects=criterion 8 of docs/specs/m4-7-1-inspections.md, on the laptop's stack and on the image a host runs: a person opens a photograph of the demo and sees the drawn picture, and the page offers to add a photograph only where this copy takes one in: where the reading's `uploads` is false it says so in a sentence and offers neither Add a photograph nor Withdraw;
// fails_when=the association has no tab Inspections or no round; the first home of the earliest round does not open beside the list; its picture is not decoded to 800 by 600 pixels, or lacks its stored size or its alternative text; where `uploads` is true the page lacks the button Add a photograph or shows the sentence; or where it is false the page lacks the sentence, or offers Add a photograph or Withdraw;
// no_claim=Chromium only; one admin and one photograph. A run meets one of the two copies: the development stack answers `uploads` true and the production one false, and the half that is not met is not tried. It reads the earliest round and its first home under All, which `inspections.spec.ts` leaves as the world's load made them, and it sends nothing but the sign-in.
test("an admin opens a photograph of the demo, and the page offers to add one only where this copy takes one in", async ({
  page,
}) => {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  const sent: string[] = [];
  page.on("request", (request) => {
    if (request.method() !== "GET") {
      sent.push(`${request.method()} ${new URL(request.url()).pathname}`);
    }
  });

  await page.goto("/signin");
  await page.getByLabel("Email").fill(ADMIN_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);

  // Into the association by its name on its row, and to its ninth tab.
  await page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name: WALKED, exact: true }) })
    .getByRole("link", { name: WALKED, exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/[a-z-]+$/);
  const under = new URL(page.url()).pathname.replace(/\/[a-z-]+$/, "");
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Inspections", exact: true })
    .click();
  await expect(page).toHaveURL(new RegExp(`${under}/inspections$`));
  const main = page.getByRole("main");
  await expect(
    main.getByRole("heading", { name: "Inspections", exact: true, level: 1 }),
  ).toBeVisible();

  // The earliest round stands last: the latest day is first.
  const rounds = main
    .getByRole("table", { name: "Rounds", exact: true })
    .locator("tbody tr");
  await expect(rounds.first()).toBeVisible();
  expect(await rounds.count()).toBeGreaterThanOrEqual(2);
  await rounds.last().getByRole("link").click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/inspections/rounds/[0-9a-f-]{36}$`),
  );

  // Every photograph of the round, by the home's label: the first home's
  // opens beside the list.
  await main
    .getByRole("combobox", { name: "Show", exact: true })
    .selectOption({ label: "All" });
  await expect(page).toHaveURL(/\?state=all$/);
  const first = main.locator("table.inspection-photographs tbody tr").first();
  await first.getByRole("link").click();
  await expect(page).toHaveURL(/\?state=all&photograph=[0-9a-f-]{36}$/);
  await expect(first).toHaveClass("chosen");
  const pane = main.locator(".inspection-pane");

  // The picture, as the browser decoded it.
  const picture = pane.locator("img.inspection-picture");
  await expect(picture).toHaveCount(1);
  await expect
    .poll(() =>
      picture.evaluate((image: HTMLImageElement) => ({
        complete: image.complete,
        width: image.naturalWidth,
        height: image.naturalHeight,
      })),
    )
    .toEqual({ complete: true, ...PICTURE });
  await expect(picture).toHaveAttribute("width", String(PICTURE.width));
  await expect(picture).toHaveAttribute("height", String(PICTURE.height));
  await expect(picture).toHaveAttribute(
    "alt",
    /^Photograph of \S.*, \S.*, taken on [A-Z][a-z]{2} [0-9]{1,2}, [0-9]{4}$/,
  );

  // What the page's reading says of this copy, asked with the page's
  // session, and the page held to it.
  const reading = await page.request.get(`/api${under}/inspections`);
  expect(reading.status()).toBe(200);
  const { uploads } = (await reading.json()) as { uploads: unknown };
  expect(typeof uploads).toBe("boolean");
  const add = main.getByRole("button", {
    name: "Add a photograph",
    exact: true,
  });
  const sentence = main.getByText(UPLOADS_OFF, { exact: true });
  if (uploads === true) {
    await expect(add).toBeVisible();
    await expect(sentence).toHaveCount(0);
  } else {
    await expect(sentence).toBeVisible();
    await expect(add).toHaveCount(0);
    await expect(
      pane.getByRole("button", { name: "Withdraw", exact: true }),
    ).toHaveCount(0);
  }

  // Nothing was sent but the sign-in.
  expect(sent).toEqual(["POST /api/auth/login"]);
});

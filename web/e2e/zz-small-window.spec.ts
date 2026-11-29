import { expect, type Page, test } from "@playwright/test";
import { answerPortal, HOME_HEADING, OWNER_NAME } from "./zz-portal-mock";
import { associationPath, signInAsAdmin, watchRequests } from "./zz-staff";

// The screens in a small window, 390 by 844 (docs/specs/
// d1-look-of-the-screens.md, D1-10): the page never scrolls sideways, the
// side navigation is a bar across the top that has lost nothing, and the
// tabs of an association scroll in their own row. It issues no command.
const SMALL = { width: 390, height: 844 };

/** How wide the document is, and how wide the window. */
function widths(page: Page): Promise<{ document: number; window: number }> {
  return page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
}

/** The document is no wider than the window: the page does not scroll
 * sideways. */
async function expectNoSidewaysScroll(page: Page, where: string) {
  const { document, window } = await widths(page);
  expect(window, where).toBe(SMALL.width);
  expect(document, where).toBeLessThanOrEqual(window);
}

// protects=a person can use the staff's sign-in and the associations on a telephone: nothing is cut off sideways, and the navigation is all there;
// fails_when=at 390 by 844 the document is wider than the window on sign-in or on the associations, the sign-in card is wider than the window, one of the eight links cannot be brought into view in the bar's own row, the brand, the email or Sign out is not shown, or the tabs push the page sideways;
// no_claim=Chromium only; one size of window; a table wider than its card scrolls inside the card, which is not tried by hand here.
test("at 390 by 844 the staff's sign-in and the associations fit the window", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);

  // Sign-in: one card, no wider than the window.
  await page.goto("/signin");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await expectNoSidewaysScroll(page, "sign-in");
  const card = await page.getByRole("main").boundingBox();
  expect(card?.width).toBeLessThanOrEqual(380);
  expect(card?.x).toBeGreaterThanOrEqual(0);
  expect((card?.x ?? 0) + (card?.width ?? 0)).toBeLessThanOrEqual(SMALL.width);

  // The associations: the navigation is a bar across the top, with the
  // brand, the eight links, who is signed in and Sign out. The eight scroll
  // sideways in the bar's own row, so each is brought into view first.
  await signInAsAdmin(page);
  const under = await associationPath(page);
  await expectNoSidewaysScroll(page, "the associations");
  const header = page.locator("header.app-header");
  const main = page.getByRole("navigation", { name: "Main", exact: true });
  for (const words of [
    "Today",
    "Work",
    "Associations",
    "Vendors",
    "Invoice inbox",
    "Lender questionnaires",
    "Agents",
    "Audit log",
  ]) {
    const link = main.getByRole("link", { name: words, exact: true });
    await expect(link).toBeVisible();
    await link.scrollIntoViewIfNeeded();
    await expect(link).toBeInViewport({ ratio: 1 });
  }
  await expect(header.locator(".brand")).toBeVisible();
  await expect(header.locator(".brand")).toHaveText("homeagent");
  await expect(header.locator(".who")).toBeVisible();
  await expect(header.locator(".who")).toHaveText("admin@example.com");
  await expect(
    header.getByRole("button", { name: "Sign out", exact: true }),
  ).toBeInViewport({ ratio: 1 });
  // A bar across the top: as wide as the window, above the page.
  const bar = await header.boundingBox();
  const content = await page.getByRole("main").boundingBox();
  expect(bar?.x).toBe(0);
  expect(bar?.width).toBe(SMALL.width);
  expect((bar?.y ?? 0) + (bar?.height ?? 0)).toBeLessThanOrEqual(
    content?.y ?? 0,
  );
  // The table of the associations is wider than the window: it scrolls
  // inside its card, and the page does not.
  const table = page.locator(".table-card").first();
  expect(
    await table.evaluate(
      (element) => element.scrollWidth > element.clientWidth,
    ),
  ).toBe(true);

  // A page of an association: the eight tabs scroll sideways in their own
  // row, and the page still does not.
  await page.goto(`${under}/trial-balance`);
  const tabs = page.getByRole("navigation", {
    name: "Association",
    exact: true,
  });
  await expect(tabs.getByRole("link")).toHaveCount(8);
  await expect(page.getByRole("table").first()).toBeVisible();
  await expectNoSidewaysScroll(page, "a trial balance");
  expect(
    await tabs.evaluate((element) => ({
      scrolls: element.scrollWidth > element.clientWidth,
      overflow: getComputedStyle(element).overflowX,
    })),
  ).toEqual({ scrolls: true, overflow: "auto" });
  // The last tab can be reached.
  const last = tabs.getByRole("link", { name: "Documents", exact: true });
  await last.scrollIntoViewIfNeeded();
  await expect(last).toBeInViewport({ ratio: 1 });
  await expectNoSidewaysScroll(page, "a trial balance, its tabs scrolled");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=an owner can read their home on a telephone: nothing is cut off sideways, and the bar holds the company, their name and Sign out;
// fails_when=at 390 by 844 the document is wider than the window on the owner's home, or a part of the bar is not shown;
// no_claim=every request to /api/portal/ is answered by the test with made-up values: no owner signs in; Chromium only; one size of window.
test("at 390 by 844 the owner's home fits the window", async ({ page }) => {
  await page.setViewportSize(SMALL);
  await answerPortal(page);
  await page.goto("/portal");
  await expect(
    page.getByRole("heading", { name: HOME_HEADING, exact: true }),
  ).toBeVisible();
  await page.getByText("Balance brought forward").waitFor();
  await expectNoSidewaysScroll(page, "the owner's home");

  const header = page.locator("header.app-header");
  await expect(header).toHaveClass("app-header top");
  await expect(header.locator(".brand")).toBeInViewport({ ratio: 1 });
  await expect(header.getByText(OWNER_NAME, { exact: true })).toBeVisible();
  await expect(
    header.getByRole("button", { name: "Sign out", exact: true }),
  ).toBeInViewport({ ratio: 1 });
  const bar = await header.boundingBox();
  expect(bar?.x).toBe(0);
  expect(bar?.width).toBe(SMALL.width);
  expect(bar?.y).toBe(0);
});

// protects=on a wide window sign-in is one card in the middle of the page, 380px wide;
// fails_when=the card is wider or narrower than 380px, or does not stand in the middle;
// no_claim=Chromium only; the owner's sign-in and sign-up pages have the same card by the same rule, and are not measured here.
test("at 1440 by 960 the staff's sign-in is a card of 380px in the middle", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.goto("/signin");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  const card = await page.getByRole("main").boundingBox();
  expect(card?.width).toBe(380);
  const middle = (card?.x ?? 0) + (card?.width ?? 0) / 2;
  expect(Math.abs(middle - 720)).toBeLessThanOrEqual(1);
  const centre = (card?.y ?? 0) + (card?.height ?? 0) / 2;
  expect(Math.abs(centre - 480)).toBeLessThanOrEqual(1);
  // The mark stands above the heading.
  const mark = await page.locator("main.signin > svg.mark").boundingBox();
  const heading = await page
    .getByRole("heading", { name: "Sign in" })
    .boundingBox();
  expect((mark?.y ?? 0) + (mark?.height ?? 0)).toBeLessThanOrEqual(
    heading?.y ?? 0,
  );
});

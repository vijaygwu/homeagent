import { expect, type Locator, type Page, test } from "@playwright/test";
import { associationPath, signInAsAdmin, watchRequests } from "./zz-staff";

// A packet on paper, with the look (docs/specs/d1-look-of-the-screens.md,
// D1-9): no side navigation and no tabs, `main` as wide as the page, no
// card a card and nothing that scrolls. What e2e/board-packet.spec.ts
// checks of a printed packet it still checks itself; this file holds what
// the look adds. It runs after that file, opens the packet it made, and
// issues no command.

type CardStyle = {
  overflowX: string;
  boxShadow: string;
  background: string;
  borderTop: string;
  radius: string;
};

/** What a browser makes of a card: how it overflows, and what it is drawn
 * with. */
function styleOf(card: Locator): Promise<CardStyle> {
  return card.evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      overflowX: style.overflowX,
      boxShadow: style.boxShadow,
      background: style.backgroundColor,
      borderTop: style.borderTopWidth,
      radius: style.borderTopLeftRadius,
    };
  });
}

const NO_CARD: CardStyle = {
  overflowX: "visible",
  boxShadow: "none",
  background: "rgba(0, 0, 0, 0)",
  borderTop: "0px",
  radius: "0px",
};

/** How wide `main` is, and how wide the page. */
function widths(page: Page) {
  return page.getByRole("main").evaluate((main) => {
    const box = main.getBoundingClientRect();
    return {
      left: box.left,
      width: box.width,
      page: document.documentElement.clientWidth,
      held: getComputedStyle(main).maxWidth,
    };
  });
}

// protects=a printed packet has no navigation on it, fills the paper, and loses no part of a wide table;
// fails_when=on paper the side navigation or the tabs show, `main` is narrower than the page or held to a width, a section of the packet still scrolls or is still drawn as a card, or the page keeps its washes;
// no_claim=Chromium only; print is checked by the styles a browser computes under print media, not on paper.
test("on paper a packet has no navigation, fills the page and cuts nothing off", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  await page.goto(`${under}/board-packets`);
  await page
    .getByRole("table", { name: "Board packets" })
    .locator("tbody tr")
    .first()
    .getByRole("link")
    .click();
  const sections = page.locator(".board-packet > section");
  await expect(sections.first()).toBeVisible();
  const header = page.locator("header.app-header");
  const tabs = page.locator('nav[aria-label="Association"]');
  const cover = page.locator(".board-packet > .packet-cover");

  // On a screen: the navigation and the tabs are there, a section of the
  // packet is a card and scrolls sideways when its table is too wide.
  await expect(header).toBeVisible();
  await expect(tabs).toBeVisible();
  await expect(
    page.getByRole("navigation", { name: "Association", exact: true }),
  ).toHaveCount(1);
  const count = await sections.count();
  expect(count).toBeGreaterThanOrEqual(7);
  for (let index = 0; index < count; index += 1) {
    const onScreen = await styleOf(sections.nth(index));
    expect(onScreen.overflowX, `section ${index} on a screen`).toBe("auto");
    expect(onScreen.boxShadow).not.toBe("none");
    expect(onScreen.background).toBe("rgb(255, 255, 255)");
    expect(onScreen.borderTop).toBe("1px");
    expect(onScreen.radius).toBe("16px");
  }
  const screen = await widths(page);
  expect(screen.held).toBe("none");
  expect(screen.left).toBeGreaterThan(252);
  expect(
    await page.evaluate(() => getComputedStyle(document.body).backgroundImage),
  ).toContain("radial-gradient");

  // On paper.
  await page.emulateMedia({ media: "print" });
  await expect(header).toBeHidden();
  await expect(tabs).toBeHidden();
  await expect(
    page.getByRole("navigation", { name: "Association", exact: true }),
  ).toHaveCount(0);
  await expect(page.getByRole("navigation", { name: "Main" })).toHaveCount(0);
  // `main` is as wide as the page: it begins at its left edge and ends at
  // its right, and is held to no width.
  const paper = await widths(page);
  expect(paper.held).toBe("none");
  expect(paper.left).toBe(0);
  expect(paper.width).toBe(paper.page);
  // No section scrolls, so that a wide table is not cut off, and no
  // section or cover is a card.
  for (let index = 0; index < count; index += 1) {
    expect(await styleOf(sections.nth(index)), `section ${index}`).toEqual(
      NO_CARD,
    );
  }
  expect(await styleOf(cover)).toEqual(NO_CARD);
  // The page has no washes.
  expect(
    await page.evaluate(() => getComputedStyle(document.body).backgroundImage),
  ).toBe("none");
  // What prints is still there.
  await expect(cover).toBeVisible();
  await expect(sections.first()).toBeVisible();
  await expect(sections.last().locator("tbody tr").first()).toBeVisible();

  // Another page of the association on paper: the same holds for a table
  // in a card that scrolls on a screen.
  await page.emulateMedia({ media: "screen" });
  await page.goto(`${under}/trial-balance`);
  const card = page.locator(".table-card").first();
  await expect(card).toBeVisible();
  expect((await styleOf(card)).overflowX).toBe("auto");
  await page.emulateMedia({ media: "print" });
  await expect(header).toBeHidden();
  await expect(tabs).toBeHidden();
  expect(await styleOf(card)).toEqual(NO_CARD);
  const onPaper = await widths(page);
  expect(onPaper.left).toBe(0);
  expect(onPaper.width).toBe(onPaper.page);
  // The trial balance has no line of links: Associations is in the side
  // navigation, which is not printed.
  await expect(page.locator("p.page-links")).toHaveCount(0);
  await page.emulateMedia({ media: "screen" });
  await expect(header).toBeVisible();
  await expect(tabs).toBeVisible();

  expect(made).toEqual(["POST /api/auth/login"]);
});

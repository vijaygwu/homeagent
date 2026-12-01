import { expect, type Locator, type Page, test } from "@playwright/test";
import { untouched } from "./inspections-rows";
import { associationPath, signInAsAdmin, watchRequests } from "./zz-staff";

// A packet on paper, with the look (docs/specs/d1-look-of-the-screens.md,
// D1-9): no side navigation and no tabs, `main` as wide as the page, no
// card a card and nothing that scrolls. What e2e/board-packet.spec.ts
// checks of a printed packet it still checks itself; this file holds what
// the look adds. It runs after that file, opens the packet it made, and
// issues no command.
//
// And a letter of a violation on paper (docs/specs/m4-7-1-inspections.md,
// criterion 24): the letter and its photograph, and nothing else. The
// letter is the first notice of a violation `inspections.spec.ts` does not
// change, which `inspections-rows.ts` names from the world's files: the
// world's company made it, and it reads the same after that file as
// before it.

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

// The names of the three kinds on a page.
const KIND_NAME = {
  lawn: "Lawn",
  trash_containers: "Trash containers",
  vehicles: "Vehicles",
};

/**
 * Every element of the page that is drawn and is neither a part of the
 * letter nor around it, each by its tag and its classes: what a sheet of
 * paper would hold beside the letter. An element is drawn when a browser
 * gives it a box with a width and a height and does not hide it.
 */
function drawnBesideTheLetter(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const letter = document.querySelector(".inspection-letter");
    if (letter === null) {
      return ["no letter"];
    }
    const drawn: string[] = [];
    for (const element of document.body.querySelectorAll("*")) {
      if (letter.contains(element) || element.contains(letter)) {
        continue;
      }
      const box = element.getBoundingClientRect();
      if (
        box.width > 0 &&
        box.height > 0 &&
        getComputedStyle(element).visibility !== "hidden"
      ) {
        const classes = element.getAttribute("class") ?? "";
        drawn.push(
          [element.tagName.toLowerCase(), ...classes.split(/\s+/)]
            .filter((part) => part !== "")
            .join("."),
        );
      }
    }
    return drawn;
  });
}

// protects=criterion 24 of docs/specs/m4-7-1-inspections.md: a letter that is printed to be given to an owner holds the letter and its photograph and nothing else: no navigation, no header of the association, no tabs, no links of the page's views, no title and no button; the letter's words are the ones the screen shows, its photograph is there, and the sheet is no card and as wide as the paper;
// fails_when=under print media, on the page of a letter, the side navigation, the header of the association, the tabs, the `nav` of the page, the page's title or the button Print is shown; any element beside the letter and what stands around it is drawn; a paragraph of the letter is hidden or reads otherwise than on the screen; the photograph is hidden or not decoded to 800 by 600; the sheet keeps its border, its ground, its shadow or its corners; or `main` does not begin at the paper's edge and fill its width; or, on a screen, one of those parts is missing, so that the test would hold nothing;
// no_claim=Chromium only; print is checked by what a browser shows and computes under print media, not on paper: where a page of paper ends is not seen, and whether the photograph is kept whole on one page is the style sheet's test. One letter, of one sighting.
test("on paper a letter's page shows the letter and its photograph, and nothing else", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const { home, kind } = untouched().putRight;
  const main = page.getByRole("main");

  // The first notice of a violation the world's company wrote up, by the
  // violation's row and the link of its notice.
  await page.goto(`${under}/inspections/violations`);
  await main
    .locator("table.inspection-violations tbody tr")
    .filter({ has: page.getByRole("link", { name: home.label, exact: true }) })
    .filter({
      has: page.getByRole("cell", { name: KIND_NAME[kind], exact: true }),
    })
    .getByRole("link", { name: home.label, exact: true })
    .click();
  await main
    .locator(".inspection-pane")
    .getByRole("link", { name: "Open letter", exact: true })
    .first()
    .click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/inspections/violations/[0-9a-f-]{36}/notices/1$`),
  );
  const letter = main.locator(".inspection-letter");
  const paragraphs = letter.locator(".inspection-letter-text p");
  const picture = letter.locator(".inspection-letter-picture img");
  const decoded = () =>
    picture.evaluate((image: HTMLImageElement) => ({
      complete: image.complete,
      width: image.naturalWidth,
      height: image.naturalHeight,
    }));
  // The nine paragraphs of a first notice.
  await expect(paragraphs).toHaveCount(9);
  await expect
    .poll(decoded)
    .toEqual({ complete: true, width: 800, height: 600 });
  const words = await paragraphs.allTextContents();

  // What a screen shows beside the letter, part by part.
  const beside = [
    page.locator("header.app-header"),
    page.locator("section.association-header"),
    page.locator('nav[aria-label="Association"]'),
    main.locator('nav[aria-label="Inspections"]'),
    main.locator("h1"),
    main.getByRole("button", { name: "Print", exact: true }),
  ];
  for (const part of beside) {
    await expect(part).toHaveCount(1);
    await expect(part).toBeVisible();
  }
  // On a screen the sheet is a card, and much is drawn beside it.
  const onScreen = await styleOf(letter);
  expect(onScreen.boxShadow).not.toBe("none");
  expect(onScreen.borderTop).toBe("1px");
  expect((await drawnBesideTheLetter(page)).length).toBeGreaterThan(10);

  // On paper: none of those parts, no navigation, no heading and no
  // button at all, and nothing drawn beside the letter.
  await page.emulateMedia({ media: "print" });
  for (const part of beside) {
    await expect(part).toBeHidden();
  }
  await expect(page.getByRole("navigation")).toHaveCount(0);
  await expect(page.getByRole("heading")).toHaveCount(0);
  await expect(page.getByRole("button")).toHaveCount(0);
  await expect(page.getByRole("link")).toHaveCount(0);
  expect(await drawnBesideTheLetter(page)).toEqual([]);

  // The letter is there, word for word, and its photograph under it.
  await expect(paragraphs).toHaveCount(9);
  for (let place = 0; place < 9; place += 1) {
    await expect(paragraphs.nth(place)).toBeVisible();
  }
  expect(await paragraphs.allTextContents()).toEqual(words);
  await expect(picture).toBeVisible();
  expect(await decoded()).toEqual({ complete: true, width: 800, height: 600 });
  const [text, shown] = [
    await letter.locator(".inspection-letter-text").boundingBox(),
    await picture.boundingBox(),
  ];
  expect((text?.y ?? 0) + (text?.height ?? 0)).toBeLessThanOrEqual(
    shown?.y ?? 0,
  );
  // The sheet is no card, and `main` is as wide as the paper.
  expect(await styleOf(letter)).toEqual(NO_CARD);
  const paper = await widths(page);
  expect(paper.held).toBe("none");
  expect(paper.left).toBe(0);
  expect(paper.width).toBe(paper.page);

  // On a screen again, everything is back.
  await page.emulateMedia({ media: "screen" });
  for (const part of beside) {
    await expect(part).toBeVisible();
  }

  expect(made).toEqual(["POST /api/auth/login"]);
});

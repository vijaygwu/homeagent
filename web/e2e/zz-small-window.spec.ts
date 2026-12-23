import { expect, type Page, test } from "@playwright/test";
import { dayInWords, rounds, ruleOf, untouched } from "./inspections-rows";
import { labelOf } from "./zz-names-file";
import {
  answerPortal,
  HOME_HEADING,
  OWNER_NAME,
  withLargeCharge,
} from "./zz-portal-mock";
import { associationPath, signInAsAdmin, watchRequests } from "./zz-staff";
import {
  answerVendorPortal,
  VENDOR_COMPANY_NAME,
  VENDOR_NAME,
  VENDOR_ROWS,
} from "./zz-vendor-portal-mock";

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
// fails_when=at 390 by 844 the document is wider than the window on sign-in or on the associations, the sign-in card is wider than the window, one of the twelve links cannot be brought into view in the bar's own row, the brand, the email or Sign out is not shown, or the tabs push the page sideways;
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
  // brand, the twelve links, who is signed in and Sign out. The twelve scroll
  // sideways in the bar's own row, so each is brought into view first.
  await signInAsAdmin(page);
  const under = await associationPath(page);
  await expectNoSidewaysScroll(page, "the associations");
  const header = page.locator("header.app-header");
  const main = page.getByRole("navigation", { name: "Main", exact: true });
  // The counts beside three links arrive after the page and make the row
  // wider, and so could push a link out of view after it was scrolled to.
  await expect(main.locator(".place-count")).toHaveCount(3);
  for (const words of [
    "Today",
    "Work",
    "Associations",
    "Vendors",
    "Invoice inbox",
    "Lender questionnaires",
    "Owner emails",
    "Owner questions",
    "Architectural requests",
    "Agents",
    "Audit log",
    "Staff",
  ]) {
    const link = main.getByRole("link", { name: words, exact: true });
    await expect(link).toBeVisible();
    await link.scrollIntoViewIfNeeded();
    await expect(link).toBeInViewport({ ratio: 1 });
  }
  await expect(header.locator(".brand")).toBeVisible();
  await expect(header.locator(".brand")).toHaveText("homeagent");
  await expect(header.locator(".who")).toBeVisible();
  await expect(header.locator(".who")).toHaveText(labelOf("admin@example.com"));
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

  // A page of an association: the eleven tabs scroll sideways in their own
  // row, and the page still does not.
  await page.goto(`${under}/trial-balance`);
  const tabs = page.getByRole("navigation", {
    name: "Association",
    exact: true,
  });
  await expect(tabs.getByRole("link")).toHaveCount(11);
  await expect(page.getByRole("table").first()).toBeVisible();
  await expectNoSidewaysScroll(page, "a trial balance");
  expect(
    await tabs.evaluate((element) => ({
      scrolls: element.scrollWidth > element.clientWidth,
      overflow: getComputedStyle(element).overflowX,
    })),
  ).toEqual({ scrolls: true, overflow: "auto" });
  // The last tab can be reached.
  const last = tabs.getByRole("link", { name: "Inspections", exact: true });
  await last.scrollIntoViewIfNeeded();
  await expect(last).toBeInViewport({ ratio: 1 });
  await expectNoSidewaysScroll(page, "a trial balance, its tabs scrolled");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=an owner can read their home on a telephone: nothing is cut off sideways, the activity does not scroll with a charge of six figures, each of the three rows is at least 44 pixels high (M2-3 criteria 28 and 30), and the bar holds the company, their name and Sign out;
// fails_when=at 390 by 844 the document is wider than the window on the owner's home, the activity's card scrolls, a row is lower than 44 pixels, or a part of the bar is not shown;
// no_claim=every request to /api/portal/ is answered by the test with made-up values: no owner signs in; Chromium only; one size of window.
test("at 390 by 844 the owner's home fits the window", async ({ page }) => {
  await page.setViewportSize(SMALL);
  await answerPortal(page);
  // The same activity with its newest charge a large one.
  await page.route("**/api/portal/units/*/activity?*", async (route) => {
    await route.fulfill({ json: withLargeCharge(12345678) });
  });
  await page.goto("/portal");
  await expect(
    page.getByRole("heading", { name: HOME_HEADING, exact: true }),
  ).toBeVisible();
  await page.getByText("Balance brought forward").waitFor();
  await expectNoSidewaysScroll(page, "the owner's home");

  // Nor does the card of the activity, which holds a charge of six figures:
  // a charge and a payment stand in one place at the end of a line.
  await expect(page.getByText("123,456.78", { exact: true })).toBeVisible();
  const card = page.locator(".portal-unit .table-card");
  await expect(card).toHaveCount(1);
  expect(await card.evaluate((one) => one.scrollWidth - one.clientWidth)).toBe(
    0,
  );
  // Each of the three rows of what an owner can do is high enough to press,
  // and so are the lines of what they asked, whose links fill them, and the
  // link at the foot.
  const rows = page.locator(".home-actions a");
  await expect(rows).toHaveCount(3);
  for (const row of await rows.all()) {
    expect((await row.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  }
  const asked = page.locator(".home-line");
  expect(await asked.count()).toBeGreaterThan(0);
  for (const line of await asked.all()) {
    await line.scrollIntoViewIfNeeded();
    const box = await line.boundingBox();
    expect(box?.height).toBeGreaterThanOrEqual(44);
    // A press on the day under the words leads where the words do.
    expect(
      await line.locator(".home-line-day").evaluate((day) => {
        const at = day.getBoundingClientRect();
        return document.elementFromPoint(
          at.x + at.width / 2,
          at.y + at.height / 2,
        )?.tagName;
      }),
    ).toBe("A");
  }
  const foot = page.getByRole("link", { name: "Bookmark your sign-in page" });
  expect((await foot.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  await page.evaluate(() => window.scrollTo(0, 0));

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

// protects=criterion 12 of docs/specs/m3-4-where-the-assessments-go.md: an owner can read where the assessments go on a telephone: nothing is cut off sideways, a table that is wider than its card scrolls inside the card, the heading, the link back to the homes and the choice of the year can be reached, and the year before and a year with no budget fit as well;
// fails_when=at 390 by 844 the document is wider than the window on the page of where the assessments go, as it opens, after a table was scrolled to its last column, in the year before or for a year with no budget; a card reaches past an edge of the window; a card whose table is wider than it does not scroll inside itself, or no card does, with five columns in each table; the last column of such a table cannot be brought into view by the card alone; the heading, the link Back to your homes, the navigation Year or one of its two links cannot be brought wholly into view without the window moving sideways; the link of 2024 does not lead to that year, marked, with three columns in each table; or a year with no budget does not show its sentence and its two links;
// no_claim=every request to /api/portal/ is answered by the test with made-up values: no owner signs in, and the answer for a year with no budget is the test's own; Chromium only; one size of window; a card at its end may leave a part of a pixel of its last column cut, which is let pass.
test("at 390 by 844 the page of where the assessments go fits the window", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  await answerPortal(page);
  await page.goto("/portal");
  const main = page.getByRole("main");
  await expect(
    main.getByRole("heading", { name: HOME_HEADING, exact: true }),
  ).toBeVisible();

  // The page, by the home's link: four tables of five columns each.
  await main
    .getByRole("link", { name: "Where the assessments go", exact: true })
    .click();
  const heading = main.getByRole("heading", {
    name: "Where the assessments go",
    exact: true,
    level: 1,
  });
  await expect(heading).toBeVisible();
  const cards = main.locator("div.table-card");
  await expect(cards).toHaveCount(4);
  for (let place = 0; place < 4; place += 1) {
    await expect(
      cards.nth(place).getByRole("columnheader"),
      `table ${place + 1}`,
    ).toHaveText(["Account", "Budget 2025", "Budget 2024", "Change", "So far"]);
  }
  await expectNoSidewaysScroll(page, "where the assessments go");

  // Each table stands in a card that is inside the window. Where the
  // table is wider than its card, the card scrolls inside itself; with
  // five columns at least one is.
  const stands = await cards.evaluateAll((elements) =>
    elements.map((card) => {
      const box = card.getBoundingClientRect();
      return {
        left: box.left,
        right: box.right,
        inside: card.clientWidth,
        scrolls: card.scrollWidth,
        table: card.querySelector("table")?.offsetWidth ?? 0,
        overflow: getComputedStyle(card).overflowX,
      };
    }),
  );
  for (const [place, card] of stands.entries()) {
    const where = `the card of table ${place + 1}`;
    expect(card.left, where).toBeGreaterThanOrEqual(0);
    expect(card.right, where).toBeLessThanOrEqual(SMALL.width);
    expect(card.table, where).toBeGreaterThan(0);
    expect(card.overflow, where).toBe("auto");
    if (card.table > card.inside) {
      expect(card.scrolls, where).toBeGreaterThan(card.inside);
    }
  }
  const wide = stands.flatMap((card, place) =>
    card.scrolls > card.inside ? [place] : [],
  );
  expect(wide.length).toBeGreaterThan(0);
  // The last column of such a table is brought into view by its card,
  // which moves, and the page still does not. A table is not a whole
  // number of pixels wide, so a card at its end can leave a part of a
  // pixel of the last column cut: ninety-nine hundredths of it show.
  for (const place of wide) {
    const where = `table ${place + 1} scrolled to its last column`;
    const card = cards.nth(place);
    const last = card.getByRole("columnheader", {
      name: "So far",
      exact: true,
    });
    await last.scrollIntoViewIfNeeded();
    await expect(last, where).toBeInViewport({ ratio: 0.99 });
    expect(
      await card.evaluate((element) => element.scrollLeft),
      where,
    ).toBeGreaterThan(0);
    expect(await page.evaluate(() => window.scrollX), where).toBe(0);
    await expectNoSidewaysScroll(page, where);
  }

  // The heading, the link back and the choice of the year are reached
  // without the window moving sideways.
  const years = main.getByRole("navigation", { name: "Year", exact: true });
  for (const [what, element] of [
    ["the heading", heading],
    [
      "the link back",
      main.getByRole("link", { name: "Back to your homes", exact: true }),
    ],
    ["the navigation Year", years],
    ["the year 2024", years.getByRole("link", { name: "2024", exact: true })],
    ["the year 2025", years.getByRole("link", { name: "2025", exact: true })],
  ] as const) {
    await element.scrollIntoViewIfNeeded();
    await expect(element, what).toBeInViewport({ ratio: 1 });
    expect(await page.evaluate(() => window.scrollX), what).toBe(0);
  }
  await expectNoSidewaysScroll(page, "where the assessments go, at its top");

  // The year before, by its link: no year stands before it, so its
  // tables have three columns, and the page still fits.
  await years.getByRole("link", { name: "2024", exact: true }).click();
  await expect(page).toHaveURL(/\/assessments\?first_month=2024-01$/);
  await expect(years.locator('[aria-current="page"]')).toHaveText(["2024"]);
  await expect(cards).toHaveCount(4);
  for (let place = 0; place < 4; place += 1) {
    await expect(
      cards.nth(place).getByRole("columnheader"),
      `table ${place + 1} of 2024`,
    ).toHaveText(["Account", "Budget 2024", "So far"]);
  }
  await expectNoSidewaysScroll(page, "where the assessments go, in 2024");

  // A year the association has no budget of: the page says so, with its
  // two links, and fits.
  await page.goto(`${new URL(page.url()).pathname}?first_month=2023-01`);
  await expect(main.locator("p")).toHaveText([
    "No budget is on record for that year.",
    "The latest budget",
    "Back to your homes",
  ]);
  await expectNoSidewaysScroll(page, "a year with no budget");
});

// protects=criterion 16 of docs/specs/m3-5-a-vendors-own-view.md: a vendor can read where its invoices stand on a telephone: nothing is cut off sideways, the bar holds the company, the vendor's name and Sign out, the three figures and the choice of what the list shows are in view as the page opens, and the table, which is wider than the window, scrolls inside its card;
// fails_when=at 390 by 844 the document is wider than the window on the vendor's page, as it opens, after the table was scrolled to its last column, or under All with "Load more"; a part of the bar is not shown; one of the three figures or of the three links of the `nav` Show is not wholly in the window as the page opens, with nothing scrolled; the card of the table reaches past an edge of the window, does not scroll inside itself, or its table is no wider than it, with seven columns; the last column cannot be brought into view by the card alone; or "Load more" cannot be brought wholly into view without the window moving sideways;
// no_claim=every request to /api/vendor-portal/ is answered by the test with made-up values: no vendor signs in; Chromium only; one size of window; a card at its end may leave a part of a pixel of its last column cut, which is let pass. The sign-in and the page that sets a password are the card every sign-in is, and are not opened here.
test("at 390 by 844 the vendor's invoices fit the window", async ({ page }) => {
  await page.setViewportSize(SMALL);
  await answerVendorPortal(page);
  await page.goto("/vendor-portal");
  const main = page.getByRole("main");
  await expect(
    main.getByRole("heading", { name: "Your invoices", exact: true, level: 1 }),
  ).toBeVisible();
  const card = main.locator("div.table-card");
  await expect(card).toHaveCount(1);
  const rows = card.locator("tbody tr");
  await expect(rows).toHaveCount(VENDOR_ROWS.notPaid);
  await expectNoSidewaysScroll(page, "the vendor's invoices");

  // The bar across the top: the company, the vendor's name and Sign out.
  const header = page.locator("header.app-header");
  await expect(header).toHaveClass("app-header top");
  await expect(header.locator(".brand")).toHaveText(VENDOR_COMPANY_NAME);
  await expect(header.locator(".brand")).toBeInViewport({ ratio: 1 });
  await expect(header.getByText(VENDOR_NAME, { exact: true })).toBeVisible();
  await expect(
    header.getByRole("button", { name: "Sign out", exact: true }),
  ).toBeInViewport({ ratio: 1 });
  const bar = await header.boundingBox();
  expect(bar?.x).toBe(0);
  expect(bar?.width).toBe(SMALL.width);
  expect(bar?.y).toBe(0);

  // The three figures and the choice are in view as the page opens, with
  // nothing scrolled: each wholly inside the window.
  expect(
    await page.evaluate(() => [window.scrollX, window.scrollY]),
    "nothing is scrolled",
  ).toEqual([0, 0]);
  const figures = main.locator(".invoice-figures dl > div");
  await expect(figures.locator("dt")).toHaveText([
    "Received",
    "Approved",
    "Paid",
  ]);
  for (let place = 0; place < 3; place += 1) {
    await expect(figures.nth(place), `figure ${place + 1}`).toBeInViewport({
      ratio: 1,
    });
  }
  const show = main.getByRole("navigation", { name: "Show", exact: true });
  await expect(show).toBeInViewport({ ratio: 1 });
  await expect(show.getByRole("link")).toHaveText(["Not paid", "Paid", "All"]);
  for (const words of ["Not paid", "Paid", "All"]) {
    await expect(
      show.getByRole("link", { name: words, exact: true }),
      words,
    ).toBeInViewport({ ratio: 1 });
  }

  // The table stands in a card that is inside the window. With seven
  // columns it is wider than its card, and the card scrolls inside itself.
  const stands = await card.evaluate((element) => {
    const box = element.getBoundingClientRect();
    return {
      left: box.left,
      right: box.right,
      inside: element.clientWidth,
      scrolls: element.scrollWidth,
      table: element.querySelector("table")?.offsetWidth ?? 0,
      overflow: getComputedStyle(element).overflowX,
    };
  });
  expect(stands.left).toBeGreaterThanOrEqual(0);
  expect(stands.right).toBeLessThanOrEqual(SMALL.width);
  expect(stands.overflow).toBe("auto");
  expect(stands.table).toBeGreaterThan(stands.inside);
  expect(stands.scrolls).toBeGreaterThan(stands.inside);
  // Its last column is brought into view by the card, which moves, and
  // the page still does not. A table is not a whole number of pixels
  // wide, so a card at its end can leave a part of a pixel of the last
  // column cut: ninety-nine hundredths of it show.
  const last = card.getByRole("columnheader", { name: "Paid", exact: true });
  await last.scrollIntoViewIfNeeded();
  await expect(last).toBeInViewport({ ratio: 0.99 });
  expect(await card.evaluate((element) => element.scrollLeft)).toBeGreaterThan(
    0,
  );
  expect(await page.evaluate(() => window.scrollX)).toBe(0);
  await expectNoSidewaysScroll(
    page,
    "the vendor's invoices, the table scrolled to its last column",
  );

  // Under All, by its link: the first page of the list with "Load more"
  // under it, which is reached without the window moving sideways.
  await show.getByRole("link", { name: "All", exact: true }).click();
  await expect(page).toHaveURL(/\/vendor-portal\?show=all$/);
  await expect(show.locator('[aria-current="page"]')).toHaveText(["All"]);
  await expect(rows).toHaveCount(VENDOR_ROWS.firstOfAll);
  const more = main.getByRole("button", { name: "Load more", exact: true });
  await more.scrollIntoViewIfNeeded();
  await expect(more).toBeInViewport({ ratio: 1 });
  expect(await page.evaluate(() => window.scrollX)).toBe(0);
  await expectNoSidewaysScroll(page, "the vendor's invoices under All");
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

// The names on a page of the three kinds the world's first file is
// written with: the kinds of the violation and of the rule line this file
// reads. The product has three more, which have no line while it runs.
const KIND_NAME = {
  lawn: "Lawn",
  trash_containers: "Trash containers",
  vehicles: "Vehicles",
};

// The two days of a notice whose draft is read and not made.
const DRAFT_NOTICE_DATE = "2025-03-12";
const DRAFT_CURE_BY = "2025-03-26";

// protects=criterion 25 of docs/specs/m4-7-1-inspections.md: a person can use the inspections on a telephone: with a photograph open beside a round's list, with a violation open and its notice form or its close form open, and on the rules with the form open, nothing moves the page sideways; the photograph and the violation stand before their lists, and every picture is drawn inside the window;
// fails_when=at 390 by 844 the document is wider than the window on a round with a photograph open, with the finding form open on it, on the violations with one open, with its notice form and a draft, with its close form and the two pictures, on the rules, or on the rules with the form open and the long title of a document chosen; the rules do not draw six cards, three with a rule's text and three that say no rule is recorded; the pane stands after its list; or a picture is not decoded or reaches past an edge of the window;
// no_claim=Chromium only; one size of window; a table wider than its card scrolls inside the card, which is not tried by hand here. Nothing is sent: each form is cancelled. The home and the violation are two that `inspections.spec.ts` does not change, which `inspections-rows.ts` names from the world's files.
test("at 390 by 844 the inspections fit the window: a round with a photograph open, a violation with its forms open, and the rules", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const main = page.getByRole("main");
  const [february, march] = rounds();
  const { stillThere, putRight } = untouched();
  const pane = main.locator(".inspection-pane");
  const list = main.locator(".inspection-list");
  const pictures = pane.locator("img.inspection-picture");
  /** This many pictures stand in the pane, each decoded and wholly
   * between the window's two edges. */
  const expectPicturesInTheWindow = async (count: number, where: string) => {
    await expect(pictures, where).toHaveCount(count);
    await expect
      .poll(
        () =>
          pictures.evaluateAll((images) =>
            images.every(
              (image) =>
                image instanceof HTMLImageElement &&
                image.complete &&
                image.naturalWidth === 800 &&
                image.naturalHeight === 600,
            ),
          ),
        { message: where },
      )
      .toBe(true);
    for (let place = 0; place < count; place += 1) {
      const box = await pictures.nth(place).boundingBox();
      expect(box?.width ?? 0, where).toBeGreaterThan(0);
      expect(box?.x ?? -1, where).toBeGreaterThanOrEqual(0);
      expect((box?.x ?? 0) + (box?.width ?? 0), where).toBeLessThanOrEqual(
        SMALL.width,
      );
    }
  };
  /** The pane stands before its list, the two one under the other. */
  const expectPaneBeforeItsList = async (where: string) => {
    const [open, below] = [await pane.boundingBox(), await list.boundingBox()];
    expect(open, where).not.toBeNull();
    expect((open?.y ?? 0) + (open?.height ?? 0), where).toBeLessThanOrEqual(
      below?.y ?? 0,
    );
  };

  // The round of February under "Finding recorded", with the photograph
  // of a home whose lawn the world's company wrote up.
  await page.goto(`${under}/inspections`);
  await main
    .getByRole("table", { name: "Rounds", exact: true })
    .getByRole("link", { name: dayInWords(february.walkedOn), exact: true })
    .click();
  await main
    .getByRole("combobox", { name: "Show", exact: true })
    .selectOption({ label: "Finding recorded" });
  await expect(list.locator("tbody tr")).toHaveCount(february.withFinding);
  await expectNoSidewaysScroll(page, "a round");
  await list
    .getByRole("link", { name: stillThere.home.label, exact: true })
    .click();
  await expect(page).toHaveURL(/[?&]photograph=[0-9a-f-]{36}$/);
  await expectPicturesInTheWindow(1, "a round with a photograph open");
  await expectPaneBeforeItsList("a round with a photograph open");
  await expectNoSidewaysScroll(page, "a round with a photograph open");
  // The form behind Record a finding, with a rule's text. It is cancelled.
  await pane
    .getByRole("button", { name: "Record a finding", exact: true })
    .click();
  const form = pane.locator("form.inspection-form");
  const offered = form
    .getByRole("combobox", { name: "Kind", exact: true })
    .locator("option");
  // The first kind the form offers, after the choice that is none.
  await form
    .getByRole("combobox", { name: "Kind", exact: true })
    .selectOption({ label: (await offered.nth(1).textContent()) ?? "" });
  await expect(form.locator(".inspection-rule-body")).toBeVisible();
  await expectNoSidewaysScroll(page, "a photograph with its finding form");
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);

  // The violations with one open, and its notice form with a draft.
  await page.goto(`${under}/inspections/violations`);
  await expect(list.locator("tbody tr").first()).toBeVisible();
  await expectNoSidewaysScroll(page, "the violations");
  await list
    .locator("tbody tr")
    .filter({
      has: page.getByRole("link", { name: putRight.home.label, exact: true }),
    })
    .filter({
      has: page.getByRole("cell", {
        name: KIND_NAME[putRight.kind],
        exact: true,
      }),
    })
    .getByRole("link", { name: putRight.home.label, exact: true })
    .click();
  await expect(pane.getByRole("heading", { level: 2 })).toHaveText(
    `${KIND_NAME[putRight.kind]}, ${putRight.home.label}, ${putRight.home.street}`,
  );
  await expectPicturesInTheWindow(1, "the violations with one open");
  await expectPaneBeforeItsList("the violations with one open");
  await expectNoSidewaysScroll(page, "the violations with one open");
  await pane
    .getByRole("button", { name: "Make a notice", exact: true })
    .click();
  await form.getByLabel("Notice date", { exact: true }).fill(DRAFT_NOTICE_DATE);
  await form.getByLabel("Put right by", { exact: true }).fill(DRAFT_CURE_BY);
  await expect(form.locator(".inspection-letter-text p")).toHaveCount(9);
  await expectNoSidewaysScroll(page, "a violation with its notice form");
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  // Its close form, as put right, with the two pictures. It is cancelled.
  await pane
    .getByRole("button", { name: "Record a closing", exact: true })
    .click();
  await form.getByRole("radio", { name: "Put right", exact: true }).check();
  await form
    .getByRole("combobox", { name: "Photograph that shows it", exact: true })
    .selectOption({ label: dayInWords(march.walkedOn) });
  await expectPicturesInTheWindow(3, "a violation with its close form");
  await expectNoSidewaysScroll(page, "a violation with its close form");
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);

  // The rules: a card for each of the six kinds, the three the world's
  // first file gives a line each with its rule's text, and the three
  // after them, which have no line while these files run, each with the
  // sentence that none is recorded. Then the form behind Record a rule
  // with the long title of the association's declaration chosen. It is
  // cancelled.
  await page.goto(`${under}/inspections/rules`);
  await expect(main.getByRole("region")).toHaveCount(6);
  await expect(main.locator(".inspection-rule-body")).toHaveCount(3);
  await expect(main.locator(".inspection-rule-none")).toHaveText([
    "No rule recorded.",
    "No rule recorded.",
    "No rule recorded.",
  ]);
  await expectNoSidewaysScroll(page, "the rules");
  await main
    .getByRole("button", { name: "Record a rule", exact: true })
    .click();
  const ruleForm = main.locator("form.inspection-form");
  await ruleForm
    .getByRole("combobox", { name: "Kind", exact: true })
    .selectOption({ label: KIND_NAME.lawn });
  await ruleForm
    .getByRole("combobox", { name: "Document", exact: true })
    .selectOption({ label: ruleOf("lawn").documentTitle });
  await expectNoSidewaysScroll(page, "the rules with the form open");
  await ruleForm.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(ruleForm).toHaveCount(0);

  expect(made).toEqual(["POST /api/auth/login"]);
});

/** How the row of links stands: how far it is scrolled, how much of it
 * shows and how long it is. */
function rowOf(page: Page) {
  return page
    .getByRole("navigation", { name: "Main", exact: true })
    .evaluate((row) => ({
      scrollLeft: row.scrollLeft,
      clientWidth: row.clientWidth,
      scrollWidth: row.scrollWidth,
    }));
}

// protects=C1-15: on a telephone the row of links opens with the link of the place a person is in wholly in view, and moves to it when the address changes, by the row alone: the page is not scrolled and does not get wider;
// fails_when=at 390 by 844, after the invoice inbox, the lender questionnaires, the agents, the audit log or the staff is loaded afresh, the marked link is cut off or out of sight until the row is moved by hand, the window is scrolled down or the document is wider than the window; the row is not moved when a link of the page or the browser's Back leads to another place; the row is moved on a page whose link shows at the row's start; or the row is scrolled in a wide window;
// no_claim=Chromium only; two sizes of window; the row is not resized while a page is open, and a link in the keyboard's place is not tried.
test("at 390 by 844 the row of links opens at the marked link, and follows the address", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const row = page.getByRole("navigation", { name: "Main", exact: true });
  const link = (words: string) =>
    row.getByRole("link", { name: words, exact: true });

  // Each of the five places whose link stands past the row's first four,
  // loaded afresh. Nothing is brought into view here: the shell has put
  // the row where the marked link shows whole.
  for (const [address, words, title] of [
    ["/invoices", "Invoice inbox", "Invoice inbox"],
    ["/questionnaires", "Lender questionnaires", "Lender questionnaires"],
    ["/agents", "Agents", "Agents"],
    ["/audit", "Audit log", "Audit log"],
    ["/staff", "Staff", "Staff"],
  ] as const) {
    await page.goto(address);
    await expect(
      page.getByRole("heading", { name: title, exact: true, level: 1 }),
    ).toBeVisible();
    await expect(link(words)).toHaveAttribute("aria-current", "page");
    await expect(link(words), address).toBeInViewport({ ratio: 1 });
    expect(await page.evaluate(() => window.scrollY), address).toBe(0);
    await expectNoSidewaysScroll(page, address);
    // The row itself was moved, and no further than it goes.
    const stands = await rowOf(page);
    expect(stands.scrollLeft, address).toBeGreaterThan(0);
    expect(stands.scrollLeft, address).toBeLessThanOrEqual(
      stands.scrollWidth - stands.clientWidth,
    );
    // The link is wholly inside the row, with its room around it. The room
    // is 4px, less the part of a pixel a row at its end cannot be moved by:
    // the links are not a whole number of pixels long.
    const [box, around] = [
      await link(words).boundingBox(),
      await row.boundingBox(),
    ];
    expect(box?.x ?? 0, address).toBeGreaterThanOrEqual((around?.x ?? 0) + 3);
    expect((box?.x ?? 0) + (box?.width ?? 0), address).toBeLessThanOrEqual(
      (around?.x ?? 0) + (around?.width ?? 0) - 3,
    );
  }

  // On the Staff page, the last place of that list, the row stands at its
  // end: its first link is out of the window, and so is Associations.
  const atStaff = await rowOf(page);
  expect(atStaff.scrollLeft).toBe(atStaff.scrollWidth - atStaff.clientWidth);
  await expect(link("Today")).not.toBeInViewport();
  await expect(link("Associations")).not.toBeInViewport();

  // The audit log has no link of its own any more: the side navigation has
  // the one it had. A link of a page is followed from Work under All,
  // where the row stands at its start: the subject of the first invoice
  // email leads to the inbox on that email. The address changes, and the
  // row moves to the link that is now marked.
  await page.goto("/work?scope=all");
  await expect(
    page.getByRole("heading", { name: "Work", exact: true, level: 1 }),
  ).toBeVisible();
  await expect(link("Work")).toHaveAttribute("aria-current", "page");
  const atWork = await rowOf(page);
  expect(atWork.scrollLeft).toBe(0);
  const subject = page
    .getByRole("main")
    .locator(".table-card", { hasText: "Invoice emails for a person" })
    .getByRole("link")
    .first();
  const words = (await subject.textContent()) ?? "";
  expect(words).not.toBe("");
  await subject.click();
  await expect(page).toHaveURL(/\/invoices\/[0-9a-f-]{36}$/);
  await expect(link("Invoice inbox")).toHaveAttribute("aria-current", "page");
  await expect(link("Invoice inbox")).toBeInViewport({ ratio: 1 });
  expect((await rowOf(page)).scrollLeft).toBeGreaterThan(atWork.scrollLeft);
  // The press lands on the email itself: its subject, the pane's heading,
  // is in the window, which is not scrolled.
  await expect(
    page
      .locator(".inbox-detail")
      .getByRole("heading", { name: words, exact: true }),
  ).toBeInViewport({ ratio: 1 });
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  await expectNoSidewaysScroll(page, "the inbox on an email, from the work");

  // Back: the work again, and its link again.
  await page.goBack();
  await expect(page).toHaveURL(/\/work\?scope=all$/);
  await expect(link("Work")).toHaveAttribute("aria-current", "page");
  await expect(link("Work")).toBeInViewport({ ratio: 1 });
  expect(await page.evaluate(() => window.scrollY)).toBe(0);

  // A place whose link shows at the row's start: the row is not moved.
  await page.goto("/today");
  await expect(
    page.getByRole("heading", { name: "Today", exact: true, level: 1 }),
  ).toBeVisible();
  await expect(link("Today")).toHaveAttribute("aria-current", "page");
  await expect(link("Today")).toBeInViewport({ ratio: 1 });
  expect((await rowOf(page)).scrollLeft).toBe(0);

  // In a wide window the links stand one above the other and nothing
  // scrolls: the row is left alone.
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.goto("/audit");
  await expect(
    page.getByRole("heading", { name: "Audit log", exact: true, level: 1 }),
  ).toBeVisible();
  await expect(link("Audit log")).toHaveAttribute("aria-current", "page");
  await expect(link("Audit log")).toBeInViewport({ ratio: 1 });
  const wide = await rowOf(page);
  expect(wide.scrollLeft).toBe(0);
  expect(wide.scrollWidth).toBeLessThanOrEqual(wide.clientWidth);

  expect(made).toEqual(["POST /api/auth/login"]);
});

/** What a browser makes of the row's backgrounds. */
function backgroundsOf(page: Page) {
  return page
    .getByRole("navigation", { name: "Main", exact: true })
    .evaluate((row) => {
      const style = getComputedStyle(row);
      return {
        attachment: style.backgroundAttachment,
        image: style.backgroundImage,
        repeat: style.backgroundRepeat,
        size: style.backgroundSize,
        position: style.backgroundPosition,
      };
    });
}

// protects=C1-16: on a telephone the row of links shows that it goes on: a shade at each edge that stays there, and over each a cover that moves with the links, so that an end of the row has none; in a wide window the row has no background;
// fails_when=at 390 by 844 the row has not four gradients, the first two do not move with the links or the last two do not stay, one repeats or is not 12px wide, a cover is not as tall as the row or a shade not two pixels less, or at 1440 by 960 the row has a background image;
// no_claim=Chromium only; the computed style is read, not the pixels: how the shade looks is judged from the photographs 26-links-start and 27-links-end, and the row at its end from 85-staff-small.
test("at 390 by 844 the row of links has a shade and a cover at each edge, and none in a wide window", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  await page.goto("/today");
  await expect(
    page.getByRole("heading", { name: "Today", exact: true, level: 1 }),
  ).toBeVisible();

  const small = await backgroundsOf(page);
  expect(small.attachment).toBe("local, local, scroll, scroll");
  expect(small.image.match(/linear-gradient\(/g)).toHaveLength(4);
  expect(small.image.match(/url\(|radial-gradient\(/g)).toBeNull();
  expect(small.repeat).toBe("no-repeat, no-repeat, no-repeat, no-repeat");
  // A cover is as tall as the row, and a shade a pixel short of the row's
  // top and of its foot: what moves with the links is drawn a part of a
  // pixel shorter than a row of 39.5px, and would not hide a taller shade.
  expect(small.size).toBe(
    "12px 100%, 12px 100%, 12px calc(100% - 2px), 12px calc(100% - 2px)",
  );
  expect(small.position).toBe("0% 50%, 100% 50%, 0% 50%, 100% 50%");
  // The row scrolls, so there is something for the shades to say.
  const stands = await rowOf(page);
  expect(stands.scrollWidth).toBeGreaterThan(stands.clientWidth);

  await page.setViewportSize({ width: 1440, height: 960 });
  await page.goto("/today");
  await expect(
    page.getByRole("heading", { name: "Today", exact: true, level: 1 }),
  ).toBeVisible();
  const wide = await backgroundsOf(page);
  expect(wide.image).toBe("none");
  expect(wide.attachment).toBe("scroll");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// --- A sign-out that failed (docs/specs/c2-a-second-round-of-repairs.md, R3,
// as the founder's session settled it in round 2) ----------------------------

const WIDE = { width: 1440, height: 960 };
// The line a failed sign-out is said in, as the spec writes it.
const NOT_SIGNED_OUT =
  "Could not sign out. You may still be signed in. Try again.";

type Box = { left: number; right: number; top: number; bottom: number };

/** Where a portal's bar and its page stand: the bar, its brand, the line
 * of a failed sign-out where one is drawn, `main`'s box and the box of
 * what `main` holds inside its padding, and how wide the document and the
 * window are. */
function standing(page: Page): Promise<{
  header: Box | null;
  brand: Box | null;
  line: Box | null;
  lineInBar: boolean;
  mainFollowsBar: boolean;
  main: Box | null;
  inside: Box | null;
  document: number;
  window: number;
}> {
  return page.evaluate(() => {
    const boxOf = (element: Element | null | undefined) => {
      if (!element) {
        return null;
      }
      const { left, right, top, bottom } = element.getBoundingClientRect();
      return { left, right, top, bottom };
    };
    const header = document.querySelector("header.app-header.top");
    const main = document.querySelector("main");
    const line = document.querySelector('p.status[role="alert"]');
    const outer = boxOf(main);
    const padding = main ? getComputedStyle(main) : null;
    const side = (name: string) =>
      Number.parseFloat(padding?.getPropertyValue(name) ?? "0");
    return {
      header: boxOf(header),
      brand: boxOf(header?.querySelector(".brand")),
      line: boxOf(line),
      lineInBar: line !== null && (header?.contains(line) ?? false),
      mainFollowsBar: header !== null && header.nextElementSibling === main,
      main: outer,
      inside: outer && {
        left: outer.left + side("padding-left"),
        right: outer.right - side("padding-right"),
        top: outer.top + side("padding-top"),
        bottom: outer.bottom - side("padding-bottom"),
      },
      document: document.documentElement.scrollWidth,
      window: window.innerWidth,
    };
  });
}

type Standing = Awaited<ReturnType<typeof standing>>;

/** What is wrong with a page whose sign-out failed, against how it stood
 * before the press: each fault in words, with its figures. Half a pixel is
 * a browser's rounding, and the line's left edge may differ from the
 * brand's by a pixel. */
function faultsAfterAFailedSignOut(
  before: Standing,
  after: Standing,
): string[] {
  const faults: string[] = [];
  const off = (one: number, other: number, by: number) =>
    Math.abs(one - other) > by;
  if (!after.lineInBar) {
    faults.push("the line is not inside the bar");
  }
  if (!after.mainFollowsBar) {
    faults.push("main is not the bar's next sibling");
  }
  if (!after.line || !after.brand || !after.header) {
    faults.push("the line, the brand or the bar is not drawn");
  } else {
    if (off(after.line.left, after.brand.left, 1)) {
      faults.push(
        `the line's left edge is at ${after.line.left}, the brand's at ${after.brand.left}`,
      );
    }
    if (after.line.left < 0 || after.line.right > after.window + 0.5) {
      faults.push(
        `the line stands from ${after.line.left} to ${after.line.right} in a window of ${after.window}`,
      );
    }
  }
  for (const [what, was, is] of [
    ["main", before.main, after.main],
    ["what main holds inside its padding", before.inside, after.inside],
  ] as const) {
    if (!was || !is) {
      faults.push(`${what} is not drawn`);
    } else if (off(was.left, is.left, 0.5) || off(was.right, is.right, 0.5)) {
      faults.push(
        `${what} stood from ${was.left} to ${was.right}, and now from ${is.left} to ${is.right}`,
      );
    }
  }
  if (
    after.main &&
    after.header &&
    off(after.main.top, after.header.bottom, 0.5)
  ) {
    faults.push(
      `main's top is at ${after.main.top}, the bar's foot at ${after.header.bottom}`,
    );
  }
  if (after.document > after.window) {
    faults.push(
      `the document is ${after.document} wide in a window of ${after.window}`,
    );
  }
  return faults;
}

/** Press Sign out on a portal's page, which the mock answers 500, and hold
 * the page to how it stood before the press: the line is said inside the
 * bar, the page is where it was, and the button can be pressed again. */
async function expectAFailedSignOutKeepsThePage(
  page: Page,
  size: { width: number },
  where: string,
): Promise<Standing> {
  const before = await standing(page);
  expect(before.window, where).toBe(size.width);
  expect(before.line, where).toBeNull();
  expect(before.mainFollowsBar, where).toBe(true);
  const bar = page.getByRole("banner");
  const button = bar.getByRole("button", { name: "Sign out", exact: true });
  await button.click();
  const line = page.getByRole("alert");
  await expect(line, where).toHaveText(NOT_SIGNED_OUT);
  await expect(line, where).toBeVisible();
  await expect(button, where).toBeEnabled();
  expect(
    faultsAfterAFailedSignOut(before, await standing(page)),
    where,
  ).toEqual([]);
  await expect(bar.locator('p.status[role="alert"]'), where).toHaveText(
    NOT_SIGNED_OUT,
  );
  return before;
}

// protects=R3.2 as the founder's session settled it in round 2: where an owner's sign-out fails, the line is said inside the bar, on a row of its own from the brand's left edge, and everything else on the page stays as it was drawn: `main` keeps its place, its width and its padding, stands directly under the bar, and nothing moves the page sideways; on the home and, by the home's link, on the page of where the assessments go; on a telephone and in a wide window;
// fails_when=at 390 by 844 or at 1440 by 960, after a sign-out that was answered 500: the line is drawn outside the bar, as between the header and `main`, where `main` is no longer the bar's next sibling and loses the rule that lays it out; the line's left edge is not the brand's within a pixel, or the line reaches past the window; `main`, or what it holds inside its padding, stands elsewhere or is wider or narrower than before the press; `main`'s top is not the bar's foot; the document is wider than the window; the button stays disabled; or the page sends anything but the two sign-outs;
// no_claim=every request to /api/portal/ is answered by the test with made-up values, the sign-out among them, with 500: no owner signs in, and no command is issued. Chromium only; two sizes of window. That the line is said at all, and when it goes, are the page tests'.
test("an owner's sign-out that failed says its line inside the bar and leaves the page as it stood, at 390 by 844 and at 1440 by 960", async ({
  page,
}) => {
  const made = watchRequests(page);
  await answerPortal(page);
  for (const size of [SMALL, WIDE]) {
    const where = `the owner's home at ${size.width} by ${size.height}`;
    await page.setViewportSize(size);
    await page.goto("/portal");
    const main = page.getByRole("main");
    await expect(
      main.getByRole("heading", { name: HOME_HEADING, exact: true }),
    ).toBeVisible();
    await page.getByText("Balance brought forward").waitFor();
    const before = await expectAFailedSignOutKeepsThePage(page, size, where);

    // The other page, by the home's link: the line is of the same session
    // and stands inside that page's bar, and `main` where the home's did.
    await main
      .getByRole("link", { name: "Where the assessments go", exact: true })
      .click();
    await expect(
      main.getByRole("heading", {
        name: "Where the assessments go",
        exact: true,
        level: 1,
      }),
    ).toBeVisible();
    await expect(main.locator("div.table-card")).toHaveCount(4);
    await expect(page.getByRole("alert")).toHaveText(NOT_SIGNED_OUT);
    expect(
      faultsAfterAFailedSignOut(before, await standing(page)),
      `the page of where the assessments go at ${size.width} by ${size.height}`,
    ).toEqual([]);
  }
  // The two sign-outs, which the mock answered in the browser, and nothing
  // else that is no GET.
  expect(made).toEqual(["POST /api/portal/logout", "POST /api/portal/logout"]);
});

// protects=R3.2 as the founder's session settled it in round 2: where a vendor's sign-out fails, the line is said inside the bar, on a row of its own from the brand's left edge, and everything else on the page stays as it was drawn: `main` keeps its place, its width and its padding, stands directly under the bar, and nothing moves the page sideways; on a telephone and in a wide window;
// fails_when=at 390 by 844 or at 1440 by 960, after a sign-out that was answered 500: the line is drawn outside the bar, as between the header and `main`, where `main` is no longer the bar's next sibling and loses the rule that lays it out; the line's left edge is not the brand's within a pixel, or the line reaches past the window; `main`, or what it holds inside its padding, stands elsewhere or is wider or narrower than before the press; `main`'s top is not the bar's foot; the document is wider than the window; the button stays disabled; or the page sends anything but the two sign-outs;
// no_claim=every request to /api/vendor-portal/ is answered by the test with made-up values, the sign-out among them, with 500: no vendor signs in, and no command is issued. Chromium only; two sizes of window. That the line is said at all, and when it goes, are the page tests'.
test("a vendor's sign-out that failed says its line inside the bar and leaves the page as it stood, at 390 by 844 and at 1440 by 960", async ({
  page,
}) => {
  const made = watchRequests(page);
  await answerVendorPortal(page);
  for (const size of [SMALL, WIDE]) {
    await page.setViewportSize(size);
    await page.goto("/vendor-portal");
    const main = page.getByRole("main");
    await expect(
      main.getByRole("heading", {
        name: "Your invoices",
        exact: true,
        level: 1,
      }),
    ).toBeVisible();
    await expect(main.locator("div.table-card tbody tr")).toHaveCount(
      VENDOR_ROWS.notPaid,
    );
    await expectAFailedSignOutKeepsThePage(
      page,
      size,
      `the vendor's invoices at ${size.width} by ${size.height}`,
    );
  }
  expect(made).toEqual([
    "POST /api/vendor-portal/logout",
    "POST /api/vendor-portal/logout",
  ]);
});

import { expect, type Page, test } from "@playwright/test";
import { labelOf } from "./zz-names-file";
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
// fails_when=at 390 by 844 the document is wider than the window on sign-in or on the associations, the sign-in card is wider than the window, one of the nine links cannot be brought into view in the bar's own row, the brand, the email or Sign out is not shown, or the tabs push the page sideways;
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
  // brand, the nine links, who is signed in and Sign out. The nine scroll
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

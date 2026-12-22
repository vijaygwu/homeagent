import { readFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";

// The association in view (docs/specs/u1-the-association-in-view.md, U1-16
// to U1-20), through the whole app and against the real server, in the
// world as `make check` leaves it: the list of the associations, the
// header above the tabs of an association, a tab after a click, a small
// window and paper. Its name puts it after the files that change the
// world, and it issues no command.
const WIDE = { width: 1440, height: 960 };
const SMALL = { width: 390, height: 844 };
const WORLD_FILE = "/repo/var/world/seed-1-full/world.json";
const ASSOCIATION_KEY = "assoc-001";
// The second association of the world, which has no books.
const OTHER_NAME = "Boone Townhomes";

// The eleven tabs, in order: the words of each and the end of its address.
// The fourth is read here and nothing is pressed on its page: this file
// issues no command, and that page's own browser file stands apart.
const TABS: [string, string][] = [
  ["Trial balance", "trial-balance"],
  ["Bills", "bills"],
  ["Bank", "bank"],
  ["Close", "close"],
  ["Statements", "statements"],
  ["Board packets", "board-packets"],
  ["Reserve plan", "reserve-plan"],
  ["Owners", "owners"],
  ["Documents", "documents"],
  ["Rule sheet", "rule-sheet"],
  ["Inspections", "inspections"],
];

/** The number of units the world gives `assoc-001`. */
function unitCount(): number {
  const world = JSON.parse(readFileSync(WORLD_FILE, "utf8"));
  return world.units.filter(
    (unit: { association: string }) => unit.association === ASSOCIATION_KEY,
  ).length;
}

/** An amount of cents as the screens write one, worked out here and not
 * taken from the screens' own code: "264,032.93", and a zero as "0.00". */
function amount(cents: number): string {
  const digits = String(Math.abs(cents)).padStart(3, "0");
  const whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${cents < 0 ? "-" : ""}${whole}.${digits.slice(-2)}`;
}

function side(page: Page): Locator {
  return page.getByRole("navigation", { name: "Main", exact: true });
}

function tabs(page: Page): Locator {
  return page.getByRole("navigation", { name: "Association", exact: true });
}

/** The header of an association, above its tabs. */
function header(page: Page): Locator {
  return page.getByRole("region", { name: "Association in view", exact: true });
}

function changeAssociation(page: Page): Locator {
  return header(page).getByRole("link", {
    name: "Change association",
    exact: true,
  });
}

/** The rows of the list of the associations. */
function rows(page: Page): Locator {
  return page.locator("table.associations tbody tr");
}

/** The row of the list that holds an association's name. */
function rowOf(page: Page, name: string): Locator {
  return rows(page).filter({
    has: page.getByRole("cell", { name, exact: true }),
  });
}

/** The outline a browser draws on an element: its style and its width. */
function outlineOf(link: Locator): Promise<{ style: string; width: string }> {
  return link.evaluate((element) => {
    const style = getComputedStyle(element);
    return { style: style.outlineStyle, width: style.outlineWidth };
  });
}

/** The document is no wider than the window: the page does not scroll
 * sideways. */
async function expectNoSidewaysScroll(page: Page, where: string) {
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window, where).toBe(SMALL.width);
  expect(widths.document, where).toBeLessThanOrEqual(widths.window);
}

// protects=U1-16: after `make check` the founder finds the list of the fifty associations with the one that has books saying what waits there, the month its books are closed through and what its two cash accounts closed that month with, and can search it and sort it;
// fails_when=the list does not hold 50 rows, the row of `assoc-001` does not say 25 waiting with a link to its work, "February 2025" and the closing balances of accounts 1000 and 1500 on the trial balance of February 2025, another row does not say 0 and "No books yet", a row links to a tab by the tab's name, "taylor home" does not leave one row or "zzz" the line for none, a press on Waiting does not put `assoc-001` first, the browser's Back from its trial balance does not find the order the list had, or anything but the sign-in is sent;
// no_claim=Chromium only; the admin; the world of seed 1 at full scale as the gate's earlier files leave it, in which one association has books; the trial balance is asked by the test itself, with the page's own session.
test("the list of the associations says what waits and how the books stand, and is searched and sorted", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const name = associationName();
  const under = await associationPath(page);

  // Fifty rows, under the eight headings, and no line of links.
  await expect(rows(page)).toHaveCount(50);
  await expect(page.getByRole("columnheader")).toHaveText([
    "Name",
    "Kind",
    "State",
    "Units",
    "Waiting",
    "Closed through",
    "Operating cash",
    "Reserve cash",
  ]);
  await expect(page.getByRole("main").locator("p.page-links")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Load more" })).toHaveCount(0);

  // The trial balance of February 2025, asked here: what the two cash
  // accounts closed the month with.
  const response = await page.request.get(
    `/api${under}/trial-balance?period=2025-02`,
  );
  expect(response.status()).toBe(200);
  const closing: Record<string, number> = {};
  for (const fund of (await response.json()).funds) {
    for (const account of fund.accounts) {
      closing[account.code] =
        account.closing_debit_cents - account.closing_credit_cents;
    }
  }
  const [operating, reserve] = [closing["1000"], closing["1500"]];
  expect(operating).toBeGreaterThan(0);
  expect(reserve).toBeGreaterThan(0);

  // The row of `assoc-001`: its name is the link to its trial balance; 25
  // wait, with a link to its work; closed through February 2025; and the
  // two figures.
  const row = rowOf(page, name);
  await expect(row).toHaveCount(1);
  const cells = row.getByRole("cell");
  await expect(cells.nth(0).getByRole("link")).toHaveAttribute(
    "href",
    `${under}/trial-balance`,
  );
  await expect(cells.nth(3)).toHaveText(String(unitCount()));
  await expect(cells.nth(4)).toHaveText("25");
  await expect(cells.nth(4).getByRole("link")).toHaveAttribute(
    "href",
    `/work?association_id=${under.replace("/associations/", "")}`,
  );
  await expect(cells.nth(5)).toHaveText("February 2025");
  await expect(cells.nth(6)).toHaveText(amount(operating ?? 0));
  await expect(cells.nth(7)).toHaveText(amount(reserve ?? 0));

  // The other forty-nine: nothing waits, and no books yet.
  const withoutBooks = rows(page).filter({
    has: page.getByRole("cell", { name: "No books yet", exact: true }),
  });
  await expect(withoutBooks).toHaveCount(49);
  const others = await withoutBooks.evaluateAll((found) =>
    found.map((entry) =>
      Array.from(entry.children).map((cell) => cell.textContent ?? ""),
    ),
  );
  for (const texts of others) {
    expect(texts.slice(4), texts[0]).toEqual(["0", "No books yet", "", ""]);
  }
  // No row links to a tab by the tab's name: the name is the way in.
  for (const [words] of TABS) {
    await expect(
      page.getByRole("main").getByRole("link", { name: words, exact: true }),
    ).toHaveCount(0);
  }
  await expect(page.getByRole("main").getByRole("link")).toHaveCount(51);

  // The search: a part of the name, in any letter case, and a text that
  // nothing holds.
  const field = page.getByLabel("Search associations");
  await field.fill("taylor home");
  await expect(rows(page)).toHaveCount(1);
  await expect(rows(page).first()).toContainText(name);
  await expect(page).toHaveURL(/\/associations\?q=taylor\+home$/);
  await field.fill("zzz");
  await expect(page.getByText("No association matches.")).toBeVisible();
  await expect(page.getByRole("table")).toHaveCount(0);
  await field.fill("");
  await expect(rows(page)).toHaveCount(50);
  await expect(page).toHaveURL(/\/associations$/);

  // At rest the list stands by name. A press on Waiting puts the
  // association that has work first.
  const sorted = page.locator("th[aria-sort]");
  await expect(sorted).toHaveText(["Name"]);
  await expect(sorted).toHaveAttribute("aria-sort", "ascending");
  await expect(rows(page).first()).not.toContainText(name);
  await page.getByRole("button", { name: "Waiting", exact: true }).click();
  await expect(page).toHaveURL(/\/associations\?sort=waiting&dir=desc$/);
  await expect(rows(page).first()).toContainText(name);
  await expect(sorted).toHaveText(["Waiting"]);
  await expect(sorted).toHaveAttribute("aria-sort", "descending");

  // Into the association by its name, and back: the list has the order it
  // had.
  await rows(page).first().getByRole("link", { name, exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`${under}/trial-balance$`));
  await page.goBack();
  await expect(page).toHaveURL(/\/associations\?sort=waiting&dir=desc$/);
  await expect(rows(page)).toHaveCount(50);
  await expect(rows(page).first()).toContainText(name);
  await expect(sorted).toHaveText(["Waiting"]);

  // Nothing was sent but the sign-in: no command, and nothing else.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U1-17: on every page of an association a person sees which association it is and how its books stand, the header asks for it once however many tabs are opened and again when the association is entered again, and Change association leads to another association on the same tab;
// fails_when=on one of the eleven tabs of `assoc-001` the header does not show its name, HOA, the world's number of units, "Closed through February 2025" or "Open from March 2025", the header's reading is asked more than once across the tabs or not again on entering again, Change association followed with Enter from Bank does not lead to the list with `tab=bank` and its sentence, the name of Boone Townhomes there does not lead to its Bank page with "No books yet" in its header, or the link from a packet or a document carries anything but the tab of its list;
// no_claim=Chromium only; the admin; two associations, one with books and one without.
test("the header says which association a person is in, asks once, and leads to another on the same tab", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const made = watchRequests(page);
  // Every reading the header asks.
  const asked: string[] = [];
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (/^\/api\/work\/associations\/[^/]+$/.test(path)) {
      asked.push(path);
    }
  });
  await signInAsAdmin(page);
  const name = associationName();
  const under = await associationPath(page);
  const reading = `/api/work${under}`;
  const units = `${unitCount()} units`;
  expect(unitCount()).toBeGreaterThan(1);

  // Into the association by its name, and through its eleven tabs: the
  // same header on each.
  await rowOf(page, name).getByRole("link", { name, exact: true }).click();
  for (const [words, end] of TABS) {
    await tabs(page).getByRole("link", { name: words, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`${under}/${end}$`));
    await expect(
      header(page).getByRole("heading", { name, exact: true, level: 2 }),
      words,
    ).toBeVisible();
    await expect(header(page).locator(".pill.kind"), words).toHaveText("hoa");
    await expect(
      header(page).getByText(units, { exact: true }),
      words,
    ).toBeVisible();
    await expect(
      header(page).getByText("Closed through February 2025", { exact: true }),
      words,
    ).toBeVisible();
    await expect(
      header(page).getByText("Open from March 2025", { exact: true }),
      words,
    ).toBeVisible();
    await expect(changeAssociation(page), words).toHaveAttribute(
      "href",
      `/associations?tab=${end}`,
    );
  }
  // The kind is drawn in upper case, by the style sheet.
  expect(
    await header(page)
      .locator(".pill.kind")
      .evaluate((pill) => getComputedStyle(pill).textTransform),
  ).toBe("uppercase");
  // One request for the header in all.
  expect(asked).toEqual([reading]);

  // Back on the list and into the association again: a second.
  await side(page)
    .getByRole("link", { name: "Associations", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations$/);
  await expect(header(page)).toHaveCount(0);
  await rowOf(page, name).getByRole("link", { name, exact: true }).click();
  await expect(
    header(page).getByRole("heading", { name, exact: true, level: 2 }),
  ).toBeVisible();
  await expect.poll(() => asked).toEqual([reading, reading]);

  // From Bank, Change association, given the keyboard's place and followed
  // with Enter: the list, which says what a person is choosing for.
  await tabs(page).getByRole("link", { name: "Bank", exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`${under}/bank$`));
  // The Bank page is drawn, as a person sees it before going on.
  await expect(
    page.getByRole("heading", { name: "Bank reconciliation", level: 1 }),
  ).toBeVisible();
  await expect(
    tabs(page).getByRole("link", { name: "Bank", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  await changeAssociation(page).focus();
  await expect(changeAssociation(page)).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/associations\?tab=bank$/);
  await expect(
    page.getByText("Choose an association to open its Bank page."),
  ).toBeVisible();
  // Another association's name leads to its Bank page, whose header shows
  // that name and that it has no books.
  await rowOf(page, OTHER_NAME)
    .getByRole("link", { name: OTHER_NAME, exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/bank$/);
  expect(new URL(page.url()).pathname.startsWith(under)).toBe(false);
  await expect(
    page.getByRole("heading", { name: "Bank reconciliation", level: 1 }),
  ).toBeVisible();
  await expect(
    header(page).getByRole("heading", {
      name: OTHER_NAME,
      exact: true,
      level: 2,
    }),
  ).toBeVisible();
  await expect(
    header(page).getByText("No books yet", { exact: true }),
  ).toBeVisible();
  await expect(header(page).getByText(name, { exact: true })).toHaveCount(0);
  await expect(changeAssociation(page)).toHaveAttribute(
    "href",
    "/associations?tab=bank",
  );
  expect(asked).toHaveLength(3);
  expect(asked[2]).not.toBe(reading);

  // From a packet the link carries the tab of the packets, and from a
  // document the tab of the documents, and nothing else.
  await page.goto(`${under}/board-packets`);
  await page
    .getByRole("table", { name: "Board packets" })
    .locator("tbody tr")
    .first()
    .getByRole("link")
    .click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/board-packets/[0-9a-f-]{36}$`),
  );
  await expect(changeAssociation(page)).toHaveAttribute(
    "href",
    "/associations?tab=board-packets",
  );
  await page.goto(`${under}/documents`);
  await page
    .getByRole("navigation", { name: "Documents", exact: true })
    .getByRole("link")
    .first()
    .click();
  await expect(page).toHaveURL(new RegExp(`${under}/documents/[0-9a-f-]{36}$`));
  await expect(changeAssociation(page)).toHaveAttribute(
    "href",
    "/associations?tab=documents",
  );

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U1-18: a tab that was clicked with a mouse has no box around it once a key is pressed, as a screenshot's keys are, and a tab reached with the keyboard keeps its outline, also after Enter has led to its page;
// fails_when=at 1440 by 960, after a click on the tab Statements and a press of Shift, the tab has an outline; or the tab Bank, given the keyboard's place after a key was pressed, has no outline of 2px, or loses it when Enter leads to the Bank page;
// no_claim=Chromium only; one modifier key, Shift; the links of the side navigation, which keep their outline after a click and a key, are not tried.
test("a tab has no outline after a click and a key, and keeps it when reached with the keyboard", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  await page.goto(`${under}/trial-balance`);
  const statements = tabs(page).getByRole("link", {
    name: "Statements",
    exact: true,
  });
  const bank = tabs(page).getByRole("link", { name: "Bank", exact: true });

  // A click with the mouse, and then a modifier key, as a screenshot's are.
  await statements.click();
  await expect(page).toHaveURL(new RegExp(`${under}/statements$`));
  await expect(statements).toHaveAttribute("aria-current", "page");
  await page.keyboard.press("Shift");
  expect((await outlineOf(statements)).style).toBe("none");

  // The keyboard's place, given to a tab after a key was pressed: the
  // outline of every link, 2px.
  await bank.focus();
  await expect(bank).toBeFocused();
  expect(await outlineOf(bank)).toEqual({ style: "solid", width: "2px" });
  // Enter follows the tab, and the outline stays on it.
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(new RegExp(`${under}/bank$`));
  await expect(bank).toHaveAttribute("aria-current", "page");
  await expect(bank).toBeFocused();
  expect(await outlineOf(bank)).toEqual({ style: "solid", width: "2px" });

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U1-19: on a telephone the list and a page of an association do not move sideways: the header wraps and every part of it is wholly in the window, the tabs scroll in their own row, and the list's table scrolls inside its card;
// fails_when=at 390 by 844 the document is wider than the window on the list or on the Bank page of `assoc-001`, the header's name, pill, units, a month or its link is cut off or out of the window, the header itself scrolls, the tabs' row does not scroll, or the list's table does not scroll inside its card;
// no_claim=Chromium only; one size of window; one association, whose name is of middling length.
test("at 390 by 844 the list and the header of an association fit the window", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const name = associationName();
  const under = await associationPath(page);

  // The list: the search is as wide as the window allows, and the table
  // scrolls inside its card.
  await expect(rows(page)).toHaveCount(50);
  await expectNoSidewaysScroll(page, "the associations");
  const field = page.getByLabel("Search associations");
  await expect(field).toBeInViewport({ ratio: 1 });
  const box = await field.boundingBox();
  expect(box?.x).toBe(16);
  expect(box?.width).toBe(SMALL.width - 32);
  const card = page.locator(".table-card").first();
  expect(
    await card.evaluate((element) => ({
      scrolls: element.scrollWidth > element.clientWidth,
      overflow: getComputedStyle(element).overflowX,
    })),
  ).toEqual({ scrolls: true, overflow: "auto" });
  // Reached by the header's link, with its sentence: still no wider.
  await page.goto("/associations?tab=bank&sort=waiting&dir=desc");
  await expect(rows(page).first()).toContainText(name);
  await expect(
    page.getByText("Choose an association to open its Bank page."),
  ).toBeInViewport({ ratio: 1 });
  await expectNoSidewaysScroll(page, "the associations, with a tab");

  // The Bank page of `assoc-001`: every part of the header is wholly in
  // the window, and the header does not scroll.
  await page.goto(`${under}/bank`);
  await expect(page.getByRole("table").first()).toBeVisible();
  const parts = [
    header(page).getByRole("heading", { name, exact: true, level: 2 }),
    header(page).locator(".pill.kind"),
    header(page).getByText(`${unitCount()} units`, { exact: true }),
    header(page).getByText("Closed through February 2025", { exact: true }),
    header(page).getByText("Open from March 2025", { exact: true }),
    changeAssociation(page),
  ];
  for (const part of parts) {
    await expect(part).toBeInViewport({ ratio: 1 });
  }
  expect(
    await header(page).evaluate((element) => ({
      scrolls: element.scrollWidth > element.clientWidth,
      overflow: getComputedStyle(element).overflowX,
      wraps: getComputedStyle(element).flexWrap,
    })),
  ).toEqual({ scrolls: false, overflow: "visible", wraps: "wrap" });
  await expectNoSidewaysScroll(page, "the bank page");
  // The tabs scroll in their own row, under the header.
  expect(
    await tabs(page).evaluate((element) => ({
      scrolls: element.scrollWidth > element.clientWidth,
      overflow: getComputedStyle(element).overflowX,
    })),
  ).toEqual({ scrolls: true, overflow: "auto" });
  const [above, below] = [
    await header(page).boundingBox(),
    await tabs(page).boundingBox(),
  ];
  expect((above?.y ?? 0) + (above?.height ?? 0)).toBeLessThanOrEqual(
    below?.y ?? 0,
  );
  const last = tabs(page).getByRole("link", {
    name: "Inspections",
    exact: true,
  });
  await last.scrollIntoViewIfNeeded();
  await expect(last).toBeInViewport({ ratio: 1 });
  await expectNoSidewaysScroll(page, "the bank page, its tabs scrolled");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U1-20: on paper a page of an association carries the association's name and nothing else of the header, and a board packet nothing of it, since its cover holds the name the packet saved;
// fails_when=under print media, on the Statements page of `assoc-001`, the header's name is hidden, or its pill, its units, a month or its link is printed, or the side navigation or the tabs are; or on a packet anything of the header is printed, or the cover is not;
// no_claim=Chromium only; print is checked by what a browser shows under print media, not on paper.
test("on paper a page of an association carries its name alone, and a packet nothing of the header", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const name = associationName();
  const under = await associationPath(page);

  await page.goto(`${under}/statements`);
  await expect(page.getByRole("table").first()).toBeVisible();
  const heading = header(page).getByRole("heading", {
    name,
    exact: true,
    level: 2,
  });
  const others = [
    header(page).locator(".pill.kind"),
    header(page).getByText(`${unitCount()} units`, { exact: true }),
    header(page).getByText("Closed through February 2025", { exact: true }),
    header(page).getByText("Open from March 2025", { exact: true }),
    changeAssociation(page),
  ];
  // On a screen: every part is there.
  await expect(heading).toBeVisible();
  for (const part of others) {
    await expect(part).toBeVisible();
  }
  await expect(page.locator("header.app-header")).toBeVisible();
  await expect(tabs(page)).toBeVisible();

  // On paper: the name alone.
  await page.emulateMedia({ media: "print" });
  await expect(heading).toBeVisible();
  for (const part of others) {
    await expect(part).toBeHidden();
  }
  await expect(
    page.locator("section.association-header > *:visible"),
  ).toHaveCount(1);
  await expect(page.locator("header.app-header")).toBeHidden();
  await expect(page.locator('nav[aria-label="Association"]')).toBeHidden();
  // The page's title is not printed: under the association's name stands
  // the statement's own heading.
  await expect(page.locator("main h1")).toHaveText("Statements");
  await expect(page.locator("main h1")).toBeHidden();
  await expect(
    page.getByRole("heading", { level: 2, name: "Balance sheet", exact: true }),
  ).toBeVisible();
  await page.emulateMedia({ media: "screen" });

  // A packet: on a screen the header is there; on paper nothing of it is,
  // and the cover, which holds the name the packet saved, is.
  await page.goto(`${under}/board-packets`);
  await page
    .getByRole("table", { name: "Board packets" })
    .locator("tbody tr")
    .first()
    .getByRole("link")
    .click();
  const cover = page.locator(".board-packet > .packet-cover");
  await expect(cover).toBeVisible();
  await expect(heading).toBeVisible();
  await page.emulateMedia({ media: "print" });
  await expect(page.locator("section.association-header")).toBeHidden();
  await expect(heading).toBeHidden();
  for (const part of others) {
    await expect(part).toBeHidden();
  }
  await expect(cover).toBeVisible();
  await expect(
    cover.getByRole("heading", { name, exact: true, level: 1 }),
  ).toBeVisible();
  await page.emulateMedia({ media: "screen" });
  await expect(heading).toBeVisible();

  expect(made).toEqual(["POST /api/auth/login"]);
});

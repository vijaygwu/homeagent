import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";

// What waits comes first and opens in one press
// (docs/specs/u4-what-waits-first.md, U4-32 to U4-34 and U4-38), in a real
// browser and against the world as `make check` leaves it before this
// file: `assoc-001` alone has books, closed through February 2025, with one
// bill to approve, the one recorded from the inbox, and 24 bills to pay,
// three packets of February and one of January, and one drafted report, of
// January, not used; the inbox holds three emails, one approved and two
// that need a person; there are three questionnaires, one finalized and two
// new; and no proposal waits. Its name puts it after every file that
// changes the world, and it issues no command: the one request it makes
// that is not a GET is the sign-in. It reads days and no time of day, so
// it sets no zone.
const SMALL = { width: 390, height: 844 };
// An id of nothing.
const MISSING = "01960000-0000-7000-8000-00000000dead";

function heading(page: Page, text: string, level = 1): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name: text, exact: true, level });
}

/** The rows of a table's body, each as the text of its cells. */
async function rows(table: Locator): Promise<string[][]> {
  return table
    .locator("tbody tr")
    .evaluateAll((found) =>
      found.map((row) =>
        Array.from(row.children).map((cell) => cell.textContent ?? ""),
      ),
    );
}

/** The document is no wider than the window: the page does not scroll
 * sideways. */
async function fits(page: Page, where: string) {
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window, where).toBe(SMALL.width);
  expect(widths.document, where).toBeLessThanOrEqual(widths.window);
}

/** The choice the field Status shows. */
function chosen(page: Page): Locator {
  return page.getByRole("main").getByLabel("Status").locator("option:checked");
}

// protects=U4-32: after `make check` the founder finds Today led by what waits by kind, with the one association that has work as the one square that can be pressed and the associations with no books behind their button; a total leads to Work on that kind, a line of bills to those bills, and an invoice email's subject to the email itself, from which Back returns to Work;
// fails_when=the list "What waits" is not the two emails, the one bill to approve and the 24 bills to pay, in that order, each with its address; more than one square is a link or it is not the square of `assoc-001` in the group of the associations with work; a pill holds a zero; a square with no books is drawn before "Show them" is pressed, the 49 are not drawn after, or one of them is a link; "24 bills to pay" does not lead to Work with that one card and its one row, or the row's link not to the 24 bills of that association; an email's subject on Work is no link to the email, the inbox does not open on it with its row marked and its reason in the pane, Back does not return to Work, or anything but the sign-in is sent;
// no_claim=Chromium only; the admin, who is assigned no association; the world of seed 1 at full scale as the gate's earlier files leave it, in which no proposal waits: a proposal's link is held by the screens' own tests.
test("Today leads with what waits, and each thing opens in one press", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const name = associationName();
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // Today under All: what waits by kind, in the order of the kinds.
  await page.goto("/today?scope=all");
  await expect(heading(page, "Today")).toBeVisible();
  const kinds = main
    .getByRole("list", { name: "What waits", exact: true })
    .getByRole("link");
  await expect(kinds).toHaveText([
    "2 invoice emails for a person",
    "1 bill to approve",
    "24 bills to pay",
  ]);
  for (const [place, kind] of [
    "invoice_email",
    "bill_to_approve",
    "bill_to_pay",
  ].entries()) {
    await expect(kinds.nth(place)).toHaveAttribute(
      "href",
      `/work?scope=all&kind=${kind}`,
    );
  }
  await expect(
    main.getByRole("link", {
      name: "2 items belong to no association",
      exact: true,
    }),
  ).toHaveAttribute("href", "/work");

  // One square is a link, Taylor's, in the group of the associations with
  // work. No pill holds a zero: no association has nothing waiting, so
  // that group is not drawn.
  const withWork = main.getByRole("region", {
    name: "1 association with work waiting",
    exact: true,
  });
  await expect(main.locator(".board a")).toHaveCount(1);
  const square = withWork.locator("a.square");
  await expect(square).toHaveCount(1);
  await expect(square.locator(".square-name")).toHaveText(name);
  await expect(square.locator(".square-state")).toHaveText("25 items waiting");
  await expect(main.getByRole("region")).toHaveCount(2);
  const pills = main.locator(".board-counts .pill");
  await expect(pills).toHaveText([
    "1 association with work waiting",
    "49 associations with no books yet",
  ]);
  for (const text of await pills.allTextContents()) {
    expect(text).not.toMatch(/^0 /);
  }
  expect(await main.textContent()).not.toMatch(/\b0 associations?\b/);

  // The associations with no books: no square until "Show them" is
  // pressed, and then 49, none a link.
  const noBooks = main.getByRole("region", {
    name: "49 associations with no books yet",
    exact: true,
  });
  await expect(noBooks.locator(".square")).toHaveCount(0);
  const fold = noBooks.getByRole("button", { name: "Show them", exact: true });
  await expect(fold).toHaveAttribute("aria-expanded", "false");
  await fold.click();
  await expect(noBooks.locator(".square")).toHaveCount(49);
  await expect(noBooks.locator(".square.no_books")).toHaveCount(49);
  await expect(noBooks.locator("a")).toHaveCount(0);
  await expect(
    noBooks.getByRole("button", { name: "Hide them", exact: true }),
  ).toHaveAttribute("aria-expanded", "true");
  await expect(main.locator(".board a")).toHaveCount(1);

  // "24 bills to pay" leads to Work on that kind: one card, with one row,
  // whose link leads to Taylor's bills of that state, where 24 rows stand.
  await kinds.nth(2).click();
  await expect(page).toHaveURL(/\/work\?scope=all&kind=bill_to_pay$/);
  await expect(heading(page, "Work")).toBeVisible();
  const cards = main.locator(".table-card");
  await expect(cards.locator("caption")).toHaveText(["Bills to pay 24"]);
  // The line's second cell holds what the 24 come to, as an amount, and
  // its third the day the first of them is due and, under it, the mark:
  // the cell's text is its two blocks, one after the other. No clock is
  // set here: the mark is of Mar 4, 2025, which is past on every day this
  // file can run.
  expect(await rows(cards.first())).toEqual([
    [
      "24 bills to pay",
      expect.stringMatching(/^\d{1,3}(,\d{3})*\.\d\d$/),
      "First due Mar 4, 2025Overdue",
      name,
    ],
  ]);
  await expect(
    main.getByRole("link", { name: "All work", exact: true }),
  ).toHaveAttribute("href", "/work?scope=all");
  const line = cards.getByRole("link", {
    name: "24 bills to pay",
    exact: true,
  });
  await expect(line).toHaveAttribute("href", `${under}/bills?status=approved`);
  await line.click();
  await expect(page).toHaveURL(new RegExp(`${under}/bills\\?status=approved$`));
  await expect(heading(page, "Bills")).toBeVisible();
  await expect(main.locator("tbody tr")).toHaveCount(24);

  // Work under All: each of the two emails is named by its subject, which
  // is the link to the email itself.
  await page.goto("/work?scope=all");
  await expect(heading(page, "Work")).toBeVisible();
  await expect(cards.locator("caption")).toHaveText([
    "Invoice emails for a person 2",
    "Bills to approve 1",
    "Bills to pay 24",
  ]);
  const emails = cards.first();
  const subjects = emails.locator("th.work-what a");
  await expect(subjects).toHaveCount(2);
  for (const subject of await subjects.all()) {
    await expect(subject).toHaveAttribute(
      "href",
      /^\/invoices\/[0-9a-f-]{36}$/,
    );
  }
  // No link of the page is named by a page or by an association.
  await expect(
    main.getByRole("link", { name: "Invoice inbox", exact: true }),
  ).toHaveCount(0);
  await expect(main.getByRole("link", { name, exact: true })).toHaveCount(0);
  const first = await rows(emails);
  const subject = first[0]?.[0] ?? "";
  const reason = (first[0]?.[1] ?? "").replace(/^Needs a person: /, "");
  expect(subject).not.toBe("");
  expect(reason).not.toBe("");

  // The first opens the inbox on that email: its row is marked, and its
  // reason is in the pane.
  const address = (await subjects.first().getAttribute("href")) ?? "";
  await subjects.first().click();
  await expect(page).toHaveURL(new RegExp(`${address}$`));
  await expect(heading(page, "Invoice inbox")).toBeVisible();
  const pane = main.locator(".inbox-detail");
  await expect(
    pane.getByRole("heading", { name: subject, exact: true, level: 2 }),
  ).toBeVisible();
  await expect(pane.locator(".needs-person")).toHaveText(
    `Needs a person: ${reason}`,
  );
  const marked = main.locator("table.emails tr.chosen");
  await expect(marked).toHaveCount(1);
  // The subject's link, `a.row-link`: a row can hold a second link, in
  // its mark of a possible duplicate.
  await expect(marked.locator("a.row-link")).toHaveText(subject);
  await expect(marked.locator("a.row-link")).toHaveAttribute(
    "aria-current",
    "page",
  );
  await expect(
    page
      .getByRole("navigation", { name: "Main", exact: true })
      .locator('a[aria-current="page"] .place-label'),
  ).toHaveText(["Invoice inbox"]);

  // Back returns to Work.
  await page.goBack();
  await expect(page).toHaveURL(/\/work\?scope=all$/);
  await expect(heading(page, "Work")).toBeVisible();
  await expect(subjects).toHaveCount(2);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U4-33: after `make check` the invoice inbox and the lender questionnaires open on what is not finished, with the list alone at the full width, and what is finished is behind "All";
// fails_when=the inbox does not open with Status on "Not finished" and the two emails that need a person, draws a pane with no email open, or its list is narrower than the page; "All" does not show three, one of them Approved; an id of nothing does not say "No such email."; the questionnaires do not open on the two that are new, or "All" does not show three, one of them Finalized; or anything but the sign-in is sent;
// no_claim=Chromium only; the admin; the world of seed 1 at full scale as the gate's earlier files leave it.
test("the inbox and the questionnaires open on what is not finished", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const main = page.getByRole("main");

  // The inbox as it opens: two rows, both of which need a person, and no
  // pane.
  await page.goto("/invoices");
  await expect(heading(page, "Invoice inbox")).toBeVisible();
  const emails = main.locator("table.emails tbody tr");
  await expect(emails).toHaveCount(2);
  await expect(chosen(page)).toHaveText("Not finished");
  await expect(main.getByLabel("Status")).toHaveValue("");
  await expect(emails.locator("td:nth-child(7)")).toHaveText([
    "Needs a person",
    "Needs a person",
  ]);
  await expect(main.locator(".inbox-detail")).toHaveCount(0);
  await expect(main.locator("tr.chosen")).toHaveCount(0);
  // The list stands at the full width: its box is as wide as the box of
  // the page's own section.
  const widths = await main.evaluate((element) => ({
    list: element.querySelector(".inbox-list")?.getBoundingClientRect().width,
    section: element.querySelector("section")?.getBoundingClientRect().width,
  }));
  expect(widths.section ?? 0).toBeGreaterThan(900);
  expect(
    Math.abs((widths.list ?? 0) - (widths.section ?? 0)),
  ).toBeLessThanOrEqual(1);

  // Under "All": three, the approved one among them.
  await main.getByLabel("Status").selectOption({ label: "All" });
  await expect(page).toHaveURL(/\/invoices\?status=all$/);
  await expect(emails).toHaveCount(3);
  await expect(
    emails.locator("td:nth-child(7)").filter({ hasText: /^Approved$/ }),
  ).toHaveCount(1);
  await expect(
    emails.locator("td:nth-child(7)").filter({ hasText: /^Needs a person$/ }),
  ).toHaveCount(2);

  // An id that names no email.
  await page.goto(`/invoices/${MISSING}`);
  await expect(heading(page, "Invoice inbox")).toBeVisible();
  const pane = main.locator(".inbox-detail");
  await expect(pane.getByText("No such email.", { exact: true })).toBeVisible();
  await expect(pane.getByRole("alert")).toHaveCount(0);
  await expect(pane.getByRole("button")).toHaveCount(0);
  await expect(emails).toHaveCount(2);
  await expect(main.locator("tr.chosen")).toHaveCount(0);

  // The questionnaires as they open: the two that are new.
  await page.goto("/questionnaires");
  await expect(heading(page, "Lender questionnaires")).toBeVisible();
  const questionnaires = main.locator(".questionnaire-table tbody tr");
  await expect(questionnaires).toHaveCount(2);
  await expect(chosen(page)).toHaveText("Not finished");
  await expect(questionnaires.locator("td:nth-child(6)")).toHaveText([
    "New",
    "New",
  ]);
  await expect(main.locator(".questionnaire-detail")).toHaveCount(0);
  // Under "All": three, the finalized one among them.
  await main.getByLabel("Status").selectOption({ label: "All" });
  await expect(page).toHaveURL(/\/questionnaires\?status=all$/);
  await expect(questionnaires).toHaveCount(3);
  await expect(
    questionnaires
      .locator("td:nth-child(6)")
      .filter({ hasText: /^Finalized$/ }),
  ).toHaveCount(1);
  await expect(
    questionnaires.locator("td:nth-child(6)").filter({ hasText: /^New$/ }),
  ).toHaveCount(2);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U4-33: after `make check` the two forms wait behind their buttons and open in place with the keyboard's place in their first field; the packets' form says which version it would make; a packet to make opens that form by its address, and closing it leaves no trace of the address in the history; and a drafted report has an address of its own;
// fails_when=a form or one of its fields is drawn before its button is pressed, the keyboard's place is not in Association or in Month once it is open or not on the button once "Cancel" has closed it, the packets' form does not say "February 2025 already has version 3. This makes version 4." or does not follow the month chosen, `?make=2025-01` does not open the form on January, "Cancel" leaves `make` in the address or Back then leads to the address with `make` and not to Work, the drafted reports of a month show another number of cards than one or lack the link to all of them, a month with no draft is not said, or anything but the sign-in is sent;
// no_claim=Chromium only; the admin; neither form is sent: that the commands are as they were is held by the two browser files that send them.
test("the two forms wait behind a button, and a packet and a drafted report have their addresses", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // "Add questionnaire": the form opens with the keyboard's place in
  // Association, and "Cancel" closes it and puts it on the button.
  await page.goto("/questionnaires");
  await expect(heading(page, "Lender questionnaires")).toBeVisible();
  const form = main.locator(".questionnaire-form");
  const add = main.getByRole("button", {
    name: "Add questionnaire",
    exact: true,
  });
  await expect(form).toHaveCount(0);
  await expect(heading(page, "New questionnaire", 2)).toHaveCount(0);
  await add.click();
  await expect(heading(page, "New questionnaire", 2)).toBeVisible();
  // A select's label is read with its options: the first field is the
  // form's first select.
  await expect(form.locator("select").first()).toBeFocused();
  await expect(
    form
      .locator("label")
      .first()
      .filter({ hasText: /^Association/ }),
  ).toHaveCount(1);
  // While the form is open the one button of that name is its own.
  await expect(add).toHaveCount(1);
  await expect(add).toHaveAttribute("type", "submit");
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(add).toHaveAttribute("type", "button");
  await expect(add).toBeFocused();

  // "Make a packet": the form opens with the keyboard's place in Month,
  // on the latest closed month, and says which version it would make.
  await page.goto(`${under}/board-packets`);
  await expect(heading(page, "Board packets")).toBeVisible();
  const open = main.getByRole("button", { name: "Make a packet", exact: true });
  const month = main.getByLabel("Month");
  const version = main.locator(".packet-form .packet-version");
  await expect(month).toHaveCount(0);
  // Before the button is pressed the headings of level 2 are the list's
  // alone: what boards commonly review stands last on the page.
  await expect(main.getByRole("heading", { level: 2 })).toHaveText([
    "What boards commonly review",
  ]);
  await open.click();
  await expect(month).toBeFocused();
  await expect(month).toHaveValue("2025-02");
  await expect(heading(page, "Make a packet", 2)).toBeVisible();
  await expect(open).toHaveCount(0);
  await expect(version).toHaveText(
    "February 2025 already has version 3. This makes version 4.",
  );
  await month.selectOption({ label: "January 2025" });
  await expect(version).toHaveText(
    "January 2025 already has version 1. This makes version 2.",
  );
  await main.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(month).toHaveCount(0);
  await expect(open).toBeFocused();
  await expect(page).toHaveURL(new RegExp(`${under}/board-packets$`));

  // The form by its address, gone to from Work: open on January. After
  // "Cancel" the address holds no `make`, and Back leads to Work, not to
  // the address with `make`.
  await page.goto("/work?scope=all");
  await expect(heading(page, "Work")).toBeVisible();
  await page.goto(`${under}/board-packets?make=2025-01`);
  await expect(heading(page, "Board packets")).toBeVisible();
  await expect(month).toHaveValue("2025-01");
  await expect(month).toBeFocused();
  await expect(version).toHaveText(
    "January 2025 already has version 1. This makes version 2.",
  );
  await main.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(month).toHaveCount(0);
  await expect(page).toHaveURL(new RegExp(`${under}/board-packets$`));
  await page.goBack();
  await expect(page).toHaveURL(/\/work\?scope=all$/);
  await expect(heading(page, "Work")).toBeVisible();

  // A drafted report's address: January's card alone, and a link to all
  // of them; a month with no draft is said.
  await page.goto(`${under}/board-packets/reports?period=2025-01`);
  await expect(heading(page, "Drafted reports")).toBeVisible();
  await expect(main.locator("section.report-draft")).toHaveCount(1);
  await expect(
    main.getByRole("region", { name: "January 2025", exact: true }),
  ).toBeVisible();
  const all = main
    .locator("p.page-links")
    .getByRole("link", { name: "All drafted reports", exact: true });
  await expect(all).toHaveAttribute("href", `${under}/board-packets/reports`);
  await page.goto(`${under}/board-packets/reports?period=2024-12`);
  await expect(
    main.getByText("No report was drafted for that month.", { exact: true }),
  ).toBeVisible();
  await expect(main.locator("section.report-draft")).toHaveCount(0);
  await expect(all).toBeVisible();

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U4-34: on a telephone Today, Work, the inbox with an email open, the questionnaires with their form open and the Board packets page with its form open fit the window, and an open email or questionnaire stands before its list, so that one press on Work lands on the thing itself;
// fails_when=at 390 by 844 one of the five has a document wider than the window; with an email open at its address under "All" the pane stands under the list, or its heading, the email's subject, is out of the window until the window is scrolled; the same of a questionnaire's pane; or the link "Close" there does not lead to the list alone;
// no_claim=Chromium only; one size of window; the page's source keeps the list before the pane, so the keyboard and a screen reader still meet the list first.
test("at 390 by 844 the pages fit the window, and an open email stands before its list", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const main = page.getByRole("main");

  await page.goto("/today?scope=all");
  await expect(heading(page, "Today")).toBeVisible();
  await expect(
    main.getByRole("list", { name: "What waits", exact: true }),
  ).toBeVisible();
  await main.getByRole("button", { name: "Show them", exact: true }).click();
  await expect(main.locator(".board .square")).toHaveCount(50);
  await fits(page, "Today, with the associations with no books shown");

  await page.goto("/work?scope=all");
  await expect(heading(page, "Work")).toBeVisible();
  await expect(main.locator(".table-card").first()).toBeVisible();
  await fits(page, "Work");

  // An email open at its address under "All", where the list holds three
  // rows: the pane stands before the list, and its heading is in the
  // window with the window not scrolled.
  await page.goto("/invoices?status=all");
  const emails = main.locator("table.emails tbody tr");
  await expect(emails).toHaveCount(3);
  const email =
    (await emails.first().getByRole("link").getAttribute("href")) ?? "";
  const subject = (await emails.first().getByRole("link").textContent()) ?? "";
  expect(email).toMatch(/^\/invoices\/[0-9a-f-]{36}\?status=all$/);
  await page.goto(email);
  const pane = main.locator(".inbox-detail");
  const title = pane.getByRole("heading", {
    name: subject,
    exact: true,
    level: 2,
  });
  await expect(title).toBeVisible();
  await expect(emails).toHaveCount(3);
  const stands = async (first: string, second: string) =>
    main.evaluate(
      (element, [one, other]) => ({
        foot: element.querySelector(one)?.getBoundingClientRect().bottom,
        top: element.querySelector(other)?.getBoundingClientRect().top,
      }),
      [first, second],
    );
  const inbox = await stands(".inbox-detail", ".inbox-list");
  expect(inbox.foot).toBeDefined();
  expect(inbox.foot ?? 0).toBeLessThanOrEqual(inbox.top ?? 0);
  await expect(title).toBeInViewport({ ratio: 1 });
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  await fits(page, "the inbox with an email open");

  // The same of a questionnaire open at its address, and its link "Close"
  // leads to the list alone.
  await page.goto("/questionnaires?status=all");
  const questionnaires = main.locator(".questionnaire-table tbody tr");
  await expect(questionnaires).toHaveCount(3);
  const questionnaire =
    (await questionnaires.first().getByRole("link").getAttribute("href")) ?? "";
  const lender =
    (await questionnaires.first().getByRole("link").textContent()) ?? "";
  expect(questionnaire).toMatch(
    /^\/questionnaires\/[0-9a-f-]{36}\?status=all$/,
  );
  await page.goto(questionnaire);
  const open = main.locator(".questionnaire-detail");
  const named = open.getByRole("heading", {
    name: lender,
    exact: true,
    level: 2,
  });
  await expect(named).toBeVisible();
  await expect(questionnaires).toHaveCount(3);
  const columns = await stands(".questionnaire-detail", ".questionnaire-list");
  expect(columns.foot).toBeDefined();
  expect(columns.foot ?? 0).toBeLessThanOrEqual(columns.top ?? 0);
  await expect(named).toBeInViewport({ ratio: 1 });
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  await fits(page, "the questionnaires with one open");
  await open.getByRole("link", { name: "Close", exact: true }).click();
  await expect(page).toHaveURL(/\/questionnaires\?status=all$/);
  await expect(open).toHaveCount(0);
  await expect(questionnaires).toHaveCount(3);

  // The questionnaires with their form open.
  await main
    .getByRole("button", { name: "Add questionnaire", exact: true })
    .click();
  await expect(heading(page, "New questionnaire", 2)).toBeVisible();
  await fits(page, "the questionnaires with their form open");

  // The Board packets page with its form open.
  await page.goto(`${under}/board-packets`);
  await expect(heading(page, "Board packets")).toBeVisible();
  await main
    .getByRole("button", { name: "Make a packet", exact: true })
    .click();
  await expect(main.getByLabel("Month")).toBeVisible();
  await expect(main.locator(".packet-version")).toBeVisible();
  await fits(page, "the Board packets page with its form open");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U4-38: the Audit log, the Invoice inbox and the Lender questionnaires have no link under their title that the side navigation has, and a person still reaches the associations from each;
// fails_when=one of the three pages holds a line of links under its title or a link named "Associations" in `main`, or the side navigation's Associations does not lead from it to the associations;
// no_claim=Chromium only; the admin. Which pages do hold a line of links is held by the screens' own test, from their sources.
test("the audit log, the inbox and the questionnaires have no link under their title", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const main = page.getByRole("main");
  const side = page.getByRole("navigation", { name: "Main", exact: true });

  for (const [address, title] of [
    ["/audit", "Audit log"],
    ["/invoices", "Invoice inbox"],
    ["/questionnaires", "Lender questionnaires"],
  ] as const) {
    await page.goto(address);
    await expect(heading(page, title)).toBeVisible();
    // The page's own rows are there, so what is counted is the page.
    await expect(main.locator("tbody tr").first()).toBeVisible();
    await expect(main.locator("p.page-links"), address).toHaveCount(0);
    await expect(
      main.getByRole("link", { name: "Associations", exact: true }),
      address,
    ).toHaveCount(0);
    // What follows the title is the row of the filter; on the inbox its two
    // tabs stand between them.
    const following = await main.locator("h1").evaluate((title) => {
      const first = title.nextElementSibling;
      return [first?.className, first?.nextElementSibling?.className];
    });
    if (address === "/invoices") {
      expect(following, address).toEqual(["inbox-tabs", "filters"]);
    } else {
      expect(following[0], address).toBe("filters");
    }
    await side.getByRole("link", { name: "Associations", exact: true }).click();
    await expect(page).toHaveURL(/\/associations$/);
    await expect(heading(page, "Associations")).toBeVisible();
  }

  expect(made).toEqual(["POST /api/auth/login"]);
});

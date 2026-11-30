import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  billsText,
  type DueBill,
  dayInWords,
  figureOf,
  firstDue,
  moneyText,
  overdueOn,
  TERMS_WORDS,
  waitingBills,
} from "./zz-due-file";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";
import { needingAttention } from "./zz-vendor-records-file";

// When a thing is due, in a real browser and against the world as
// `make check` leaves it before this file (docs/specs/w1-when-it-is-due.md,
// W1-38): `assoc-001` alone has books, with 25 bills that wait, none with
// a due day stored, and of the three questionnaires the one
// `lender-questionnaire.spec.ts` took in came with a return-by day and a
// contact. Its name puts it after every file that changes the world, and
// it issues no command: the one request it makes that is not a GET is the
// sign-in.
//
// What the pages must show is worked out in `zz-due-file.ts` from the
// files the world was loaded and replayed from, and from nothing the
// product answers: the bills that wait, each with its invoice day plus
// thirty days.
//
// Every clock of the file is set, to noon of a stated day in the zone
// named here, so that no assertion hangs on the day the file runs: a mark
// of what is overdue comes from the reader's own day. In March and April
// 2025, from March 9 on, Los Angeles is seven hours behind UTC.
const ZONE = "America/Los_Angeles";
const WIDE = { width: 1440, height: 960 };
const SMALL = { width: 390, height: 844 };
// The questionnaire the earlier file took in: its lender, the day it is
// to be returned by, and its made-up contact.
const LENDER = "Harbor Light Mortgage";
const RETURN_BY = "2025-03-28";
const CONTACT = ["Ines Calloway", "ines.calloway@example.com", "555-0163"];

test.use({ viewport: WIDE, timezoneId: ZONE });

/** Noon of a day in Los Angeles, as a moment. */
function noonOf(day: string): Date {
  return new Date(`${day}T12:00:00-07:00`);
}

/** A day as the pages write it, back as it is stored: "Mar 4, 2025" is
 * "2025-03-04". */
function dayOfWords(words: string): string {
  const found = /^([A-Z][a-z]{2}) (\d{1,2}), (\d{4})$/.exec(words);
  expect(found, `"${words}" is a day in words`).not.toBeNull();
  const months = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
  ];
  const month = months.indexOf(found?.[1] ?? "") + 1;
  return `${found?.[3]}-${String(month).padStart(2, "0")}-${(found?.[2] ?? "").padStart(2, "0")}`;
}

/** Whole cents from an amount as the pages write it. */
function centsOf(text: string): number {
  expect(text).toMatch(/^\d{1,3}(,\d{3})*\.\d{2}$/);
  return Number(text.replace(/[,.]/g, ""));
}

function heading(page: Page, name: string, level = 1): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name, exact: true, level });
}

/** One of the figures at the top of the Bills page, by its name. */
function figure(page: Page, name: string) {
  const part = page
    .locator(".bill-figures dl > div")
    .filter({ has: page.locator("dt", { hasText: new RegExp(`^${name}$`) }) });
  return {
    value: part.locator("dd").first(),
    note: part.locator("dd.figure-note"),
  };
}

/** What a row of the list of the bills shows of its bill: the admin's row
 * begins with a tick, so the bill's first cell is the second. */
type Shown = {
  days: string[];
  terms: string[];
  marks: string[];
  number: string;
  amount: string;
};

async function shownRows(page: Page): Promise<Shown[]> {
  return page.locator("table.bills tbody tr").evaluateAll((rows) =>
    rows.map((row) => {
      const cells = Array.from(row.children);
      const first = cells[1];
      const texts = (selector: string) =>
        Array.from(first?.querySelectorAll(selector) ?? []).map(
          (element) => element.textContent ?? "",
        );
      return {
        days: texts(".day-line"),
        terms: texts(".terms"),
        marks: texts(".pill"),
        number: cells[3]?.textContent ?? "",
        amount: cells[7]?.textContent ?? "",
      };
    }),
  );
}

/** The document is no wider than the window. */
async function expectNoSidewaysScroll(page: Page, where: string) {
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window, where).toBe(SMALL.width);
  expect(widths.document, where).toBeLessThanOrEqual(widths.window);
}

/**
 * The Bills page under "Unpaid" on a day of the browser's clock, held to
 * the world's files: the rows stand by due day, never a later day before
 * an earlier one; each row's first cell holds its invoice day, its due
 * day and the terms nobody gave; exactly the rows that are overdue on
 * that day carry the mark; and the figure "Overdue" is the count and the
 * sum of those bills, by the files and by the rows that carry the mark.
 */
async function expectBillsOn(
  page: Page,
  under: string,
  day: string,
  waiting: readonly DueBill[],
): Promise<DueBill[]> {
  await page.clock.setFixedTime(noonOf(day));
  await page.goto(`${under}/bills`);
  await expect(heading(page, "Bills")).toBeVisible();
  await expect(page.getByLabel("Status")).toHaveValue("");
  const rows = page.locator("table.bills tbody tr");
  await expect(rows).toHaveCount(waiting.length);
  const shown = await shownRows(page);

  // By the helper's days, the earliest first: the rows hold the same
  // bills in the same order of days.
  expect(
    shown.map((row) => row.days.map(dayOfWords)),
    `the days of the rows on ${day}`,
  ).toEqual(waiting.map((bill) => [bill.invoiceDate, bill.dueDate]));
  const dueDays = shown.map((row) => dayOfWords(row.days[1] ?? ""));
  expect([...dueDays].sort(), "never a later day before an earlier").toEqual(
    dueDays,
  );
  // The same bills, each once.
  expect(shown.map((row) => row.number).sort()).toEqual(
    waiting.map((bill) => bill.invoiceNumber).sort(),
  );
  // No bill of the world has a day stored: each says that its day is
  // assumed.
  expect(shown.map((row) => row.terms)).toEqual(
    waiting.map(() => [TERMS_WORDS]),
  );

  // The mark: on exactly the bills due before the day. Two bills of one
  // due day are held to no order between them, so the numbers are
  // compared in the order of their texts.
  const overdue = overdueOn(waiting, day);
  expect(
    shown
      .filter((row) => row.marks.length > 0)
      .map((row) => row.number)
      .sort(),
    `the rows that carry the mark on ${day}`,
  ).toEqual(overdue.map((bill) => bill.invoiceNumber).sort());
  // And they are the first rows: no row without the mark stands before
  // one that carries it.
  expect(
    shown.map((row) => row.marks.length > 0),
    `the marked rows stand first on ${day}`,
  ).toEqual(shown.map((_, place) => place < overdue.length));
  for (const row of shown) {
    expect(row.marks.length === 0 || row.marks.join() === "Overdue").toBe(true);
  }
  await expect(
    rows.locator("td:nth-child(2) .pill").first(),
    "the mark is the amber pill",
  ).toHaveClass("pill amber");

  // The figure: the files' count and total, and the count and the sum of
  // the rows that carry the mark.
  const expected = figureOf(overdue);
  await expect(figure(page, "Overdue").value).toHaveText(
    moneyText(expected.cents),
  );
  await expect(figure(page, "Overdue").note).toHaveText(
    billsText(expected.count),
  );
  const marked = shown.filter((row) => row.marks.length > 0);
  expect(marked.length).toBe(expected.count);
  expect(
    marked.reduce((total, row) => total + centsOf(row.amount), 0),
    "the sum of the rows that carry the mark",
  ).toBe(expected.cents);
  return overdue;
}

// protects=W1-38: in the world `make check` leaves, the bills that wait stand by due day, each row shows its invoice day, its due day and that the day is assumed, exactly the bills that are overdue on the browser's own day carry the mark, the figure "Overdue" is their count and their total by the world's own files, and a bill due on the day itself is not overdue; under "All" the newest invoice stands first;
// fails_when=a row stands before one that is due earlier, a row's days or terms differ from the invoice day and the day thirty days after it worked out from events.jsonl and replay-report.json, a row that is not overdue on the clock's day carries the mark or one that is lacks it, the figure differs from the files' or from the rows', the two days do not differ by the bills due on Mar 14, 2025, the list under "All" does not begin with the newest invoice, or the page sends anything but the sign-in;
// no_claim=Chromium only; the admin; one zone; the world of seed 1 at full scale, in which no bill has a due day stored, so "Net 15" and a stored day are the screens' tests' and the inbox's own browser file's; two bills of one due day are held to no order between them here.
test("the bills that wait stand by due day, and what is overdue is the world's on two days", async ({
  page,
}) => {
  const made = watchRequests(page);
  const waiting = waitingBills();
  // What `make check` leaves: 24 bills to pay and the one of the inbox to
  // approve, which is due last.
  expect(waiting.length).toBeGreaterThanOrEqual(3);
  expect(waiting[waiting.length - 1]?.invoiceNumber).toBe("DEMO-0001");

  await signInAsAdmin(page);
  const under = await associationPath(page);

  // On Mar 15, 2025, and on the day before it.
  const onThe15th = await expectBillsOn(page, under, "2025-03-15", waiting);
  const onThe14th = await expectBillsOn(page, under, "2025-03-14", waiting);
  // The two differ by the bills due on Mar 14, 2025: they are not overdue
  // on that day, and are on the day after it.
  const dueOnThe14th = waiting.filter((bill) => bill.dueDate === "2025-03-14");
  expect(dueOnThe14th.length).toBeGreaterThan(0);
  expect(onThe15th.map((bill) => bill.invoiceNumber)).toEqual([
    ...onThe14th.map((bill) => bill.invoiceNumber),
    ...dueOnThe14th.map((bill) => bill.invoiceNumber),
  ]);
  // Some are overdue and some are not: the mark is no constant.
  expect(onThe14th.length).toBeGreaterThan(0);
  expect(onThe15th.length).toBeLessThan(waiting.length);

  // Under "All" the newest invoice stands first, as it did: the bill of
  // the inbox, and after it no row with a later invoice day.
  await page.getByLabel("Status").selectOption({ label: "All" });
  const rows = page.locator("table.bills tbody tr");
  await expect(rows.first().locator("td").nth(3)).toHaveText("DEMO-0001");
  const all = await shownRows(page);
  expect(all.length).toBeGreaterThan(waiting.length);
  const invoiceDays = all.map((row) => dayOfWords(row.days[0] ?? ""));
  expect([...invoiceDays].sort().reverse()).toEqual(invoiceDays);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=W1-38 and look rule 15: at 1440 by 960, on a day when every bill that waits is overdue and reads "Net 30, the default", the Bills table is no wider than its card and the button of its first and of its last row stands inside the card; and the confirmation to pay two bills by bank transfer, one of them of the vendor with no tax form, holds seven columns, a field in each row, that vendor's mark in the cell of its name and each bill's day, terms and mark under Due, inside its card;
// fails_when=the table is wider than its card, a row's button stands past the card's edge, a row that waits lacks the mark or its terms on that day, the confirmation's headings are not the seven with Due after Invoice number and Reference last, a row lacks its field, the mark of the vendor or its day, terms and mark, the vendor's name or its mark is broken over two lines or the mark leaves its cell, the confirmation's table is wider than its card, Cancel does not bring the list back, or the page sends anything but the sign-in;
// no_claim=Chromium only; one size of window; the admin, who is offered the ticks; nothing is paid: the confirmation is cancelled. The two widths are printed for the build's record and are held to each other, not to a number.
test("at 1440 by 960 the table and the confirmation to pay stay inside their cards", async ({
  page,
}) => {
  const made = watchRequests(page);
  const waiting = waitingBills();
  const [noTaxForm] = needingAttention("2026-12-15").filter(
    (vendor) => vendor.state === "no_tax_form",
  );
  expect(noTaxForm, "a vendor of the file has no tax form").toBeTruthy();

  // Noon of Apr 30, 2025: every bill that waits is due before it.
  expect(overdueOn(waiting, "2025-04-30")).toHaveLength(waiting.length);
  await page.clock.setFixedTime(noonOf("2025-04-30"));
  await signInAsAdmin(page);
  const under = await associationPath(page);
  await page.goto(`${under}/bills`);
  await expect(heading(page, "Bills")).toBeVisible();
  const rows = page.locator("table.bills tbody tr");
  await expect(rows).toHaveCount(waiting.length);
  // Every row carries the mark and the longest terms there are.
  await expect(rows.locator("td:nth-child(2) .pill")).toHaveText(
    waiting.map(() => "Overdue"),
  );
  await expect(rows.locator("td:nth-child(2) .terms")).toHaveText(
    waiting.map(() => TERMS_WORDS),
  );

  // The table is no wider than its card, and the first and the last
  // row's buttons stand inside it.
  const card = page
    .locator("div.table-card")
    .filter({ has: page.locator("table.bills") });
  const widths = await card.evaluate((element) => ({
    table: element.querySelector("table")?.getBoundingClientRect().width ?? 0,
    card: element.clientWidth,
    scrolls: element.scrollWidth > element.clientWidth,
  }));
  console.log(
    `zz-due: at 1440 by 960 the Bills table is ${widths.table}px wide in a card of ${widths.card}px`,
  );
  expect(widths.table).toBeLessThanOrEqual(widths.card);
  expect(widths.scrolls).toBe(false);
  const edge = await card.boundingBox();
  for (const row of [rows.first(), rows.last()]) {
    const button = await row.getByRole("button").boundingBox();
    expect(button).not.toBeNull();
    expect((button?.x ?? 0) + (button?.width ?? 0)).toBeLessThanOrEqual(
      (edge?.x ?? 0) + (edge?.width ?? 0),
    );
  }

  // The confirmation to pay two bills by bank transfer, at its widest:
  // the bill of the vendor with no tax form and the bill due first.
  const marked = rows.filter({
    has: page.getByRole("link", { name: noTaxForm?.name ?? "", exact: true }),
  });
  await expect(marked).toHaveCount(1);
  const approved = rows.filter({
    has: page.locator(".pill", { hasText: /^To pay$/ }),
    hasNot: page.getByRole("link", {
      name: noTaxForm?.name ?? "",
      exact: true,
    }),
  });
  await approved.first().getByRole("checkbox").check();
  await marked.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Pay 2 bills", exact: true }).click();
  const paying = page.locator("section.confirmation");
  await expect(heading(page, "Pay 2 bills", 2)).toBeVisible();
  await paying.getByLabel("Method").selectOption("Bank transfer");
  const confirmed = paying.locator("table.confirmation-bills");
  await expect(confirmed.locator("thead th")).toHaveText([
    "Vendor",
    "Invoice number",
    "Due",
    "Account",
    "Fund",
    "Amount",
    "Reference",
  ]);
  const paid = confirmed.locator("tbody tr");
  await expect(paid).toHaveCount(2);
  // A field in each row, and under Due each bill's day, terms and mark.
  await expect(paid.locator("td:nth-child(7) input")).toHaveCount(2);
  await expect(paid.locator("td:nth-child(3) .day-line")).toHaveCount(2);
  await expect(paid.locator("td:nth-child(3) .terms")).toHaveText([
    TERMS_WORDS,
    TERMS_WORDS,
  ]);
  await expect(paid.locator("td:nth-child(3) .pill")).toHaveText([
    "Overdue",
    "Overdue",
  ]);
  // Each day under Due is the day thirty days after the bill's invoice
  // day, by the world's files.
  const numbers = await paid.locator("td:nth-child(2)").allTextContents();
  const dueOf = (number: string) =>
    dayInWords(
      waiting.find((bill) => bill.invoiceNumber === number)?.dueDate ?? "",
    );
  await expect(paid.locator("td:nth-child(3) .day-line")).toHaveText(
    numbers.map(dueOf),
  );
  // The vendor's mark in the cell of its name, after the name, in that
  // bill's row. At this, the table's widest, the cell has no room for the
  // two on one line: the mark stands under the name, whole, and the name
  // is not broken.
  const markedRow = paid.filter({ hasText: noTaxForm?.name ?? "" });
  const vendorCell = markedRow.locator("td").first();
  await expect(vendorCell).toHaveText(
    `${noTaxForm?.name ?? ""} No tax form on file`,
  );
  await expect(vendorCell.locator(".pill")).toHaveClass("pill amber");
  const place = await vendorCell.evaluate((cell) => {
    const mark = cell.querySelector(".pill")?.getBoundingClientRect();
    const name = cell.firstChild;
    const range = document.createRange();
    if (name) {
      range.selectNodeContents(name);
    }
    return {
      nameLines: range.getClientRects().length,
      markLines: cell.querySelector(".pill")?.getClientRects().length ?? 0,
      markInside:
        mark !== undefined &&
        mark.left >= cell.getBoundingClientRect().left &&
        mark.right <= cell.getBoundingClientRect().right,
    };
  });
  expect(place).toEqual({ nameLines: 1, markLines: 1, markInside: true });
  // The table stays inside its card.
  const payingCard = paying
    .locator("div.table-card")
    .filter({ has: page.locator("table.confirmation-bills") });
  const payingWidths = await payingCard.evaluate((element) => ({
    table: element.querySelector("table")?.getBoundingClientRect().width ?? 0,
    card: element.clientWidth,
    scrolls: element.scrollWidth > element.clientWidth,
  }));
  console.log(
    `zz-due: at 1440 by 960 the confirmation's table is ${payingWidths.table}px wide in a card of ${payingWidths.card}px`,
  );
  expect(payingWidths.table).toBeLessThanOrEqual(payingWidths.card);
  expect(payingWidths.scrolls).toBe(false);

  // Cancel: nothing is paid, and the list is back.
  await paying.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(paying).toHaveCount(0);
  await expect(rows).toHaveCount(waiting.length);
  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=W1-38: the questionnaire that came with a return-by day stands first under "Not finished", with that day in words under the day it was received; it carries the mark two days after that day and not on the day itself; opened, it shows its return-by day and its contact as text; and a questionnaire that came with no day says so;
// fails_when=the first row is not that questionnaire, its first cell does not hold its two days, the mark stands on Mar 28, 2025 or is missing on Mar 30, 2025, another row does not read "No day given", the opened questionnaire lacks its day, its mark or a part of its contact, the contact's address is a link, or the page sends anything but the sign-in;
// no_claim=Chromium only; the admin; one zone; the one questionnaire of the world with a return-by day, which a person's presses took in in `lender-questionnaire.spec.ts`; the order of several with days is the server's tests'.
test("the questionnaire to return first stands first, and its mark is of the page's day", async ({
  page,
}) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const main = page.getByRole("main");
  const rows = main.locator(".questionnaire-table tbody tr");
  const firstCell = rows.first().locator("td").first();

  // Two days after the day: the mark stands.
  await page.clock.setFixedTime(noonOf("2025-03-30"));
  await page.goto("/questionnaires");
  await expect(heading(page, "Lender questionnaires")).toBeVisible();
  await expect(page.getByLabel("Status")).toHaveValue("");
  // Not finished: the one the earlier file took in and the new one of the
  // gate's script.
  await expect(rows).toHaveCount(2);
  await expect(rows.first().locator("a.row-link")).toHaveText(LENDER);
  await expect(firstCell.locator(".day-line")).toHaveText([
    "Mar 12, 2025",
    dayInWords(RETURN_BY),
  ]);
  await expect(firstCell.locator(".pill")).toHaveText(["Overdue"]);
  await expect(firstCell.locator(".pill")).toHaveClass("pill amber");
  // The other came with no day, says so, and carries no mark.
  const other = rows.nth(1).locator("td").first();
  await expect(other.locator(".day-line").nth(1)).toHaveText("No day given");
  await expect(other.locator(".pill")).toHaveCount(0);

  // Opened: its return-by day with the mark, and its contact, as text.
  await rows.first().locator("a.row-link").click();
  const detail = main.locator(".questionnaire-detail");
  await expect(
    detail.getByRole("heading", { name: LENDER, exact: true }),
  ).toBeVisible();
  const value = (term: string) =>
    detail
      .locator("dl.questionnaire-return dt", {
        hasText: new RegExp(`^${term}$`),
      })
      .locator("+ dd");
  await expect(value("Return by")).toContainText(dayInWords(RETURN_BY));
  await expect(value("Return by").locator(".pill")).toHaveText(["Overdue"]);
  await expect(value("Lender's contact").locator(".contact-line")).toHaveText(
    CONTACT,
  );
  // Text and no link: nothing of the contact can be followed or sent to.
  await expect(detail.locator("dl.questionnaire-return a")).toHaveCount(0);

  // On the day itself: no mark, in the list or on the opened one.
  await page.clock.setFixedTime(noonOf(RETURN_BY));
  await page.goto("/questionnaires");
  await expect(heading(page, "Lender questionnaires")).toBeVisible();
  await expect(rows).toHaveCount(2);
  await expect(rows.first().locator("a.row-link")).toHaveText(LENDER);
  await expect(firstCell.locator(".day-line")).toHaveText([
    "Mar 12, 2025",
    dayInWords(RETURN_BY),
  ]);
  await expect(firstCell.locator(".pill")).toHaveCount(0);
  await rows.first().locator("a.row-link").click();
  await expect(value("Return by")).toHaveText(dayInWords(RETURN_BY));
  await expect(value("Return by").locator(".pill")).toHaveCount(0);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=W1-38: on Work a line of bills shows the day the first of its bills is due, by the world's own files, and the mark where the page's day is after it and nowhere else;
// fails_when=a line's third cell does not read "First due" and the earliest due day of its bills worked out from the world's files, the line whose day is past on the clock's day lacks the mark, the line whose day is not past carries it, or the page sends anything but the sign-in;
// no_claim=Chromium only; the admin; one zone; the two lines of `assoc-001`; a proposal's return-by day is the screens' tests' and the server's: no proposal of a questionnaire waits in this world.
test("Work shows the day the first bill of a line is due, with the mark from the page's day", async ({
  page,
}) => {
  const made = watchRequests(page);
  const waiting = waitingBills();
  const toApprove = firstDue(waiting, "open") ?? "";
  const toPay = firstDue(waiting, "approved") ?? "";
  // The line to pay is due first, and a day stands between the two.
  expect(toPay < "2025-03-15").toBe(true);
  expect(toApprove > "2025-03-15").toBe(true);

  await page.clock.setFixedTime(noonOf("2025-03-15"));
  await signInAsAdmin(page);
  const under = await associationPath(page);
  await page.goto(`/work?association_id=${under.split("/").pop()}`);
  await expect(heading(page, "Work")).toBeVisible();
  await expect(heading(page, associationName(), 2)).toBeVisible();
  const cards = page.getByRole("main").locator(".table-card");
  await expect(cards.locator("caption")).toHaveText([
    /^Bills to approve /,
    /^Bills to pay /,
  ]);
  const day = (card: Locator) => card.locator("tbody tr td:nth-child(3)");
  // The line to approve: its first due day, which is not past.
  await expect(day(cards.nth(0)).locator(".day-line")).toHaveText([
    `First due ${dayInWords(toApprove)}`,
  ]);
  await expect(day(cards.nth(0)).locator(".pill")).toHaveCount(0);
  // The line to pay: its first due day, which is past, with the mark.
  await expect(day(cards.nth(1)).locator(".day-line")).toHaveText([
    `First due ${dayInWords(toPay)}`,
  ]);
  await expect(day(cards.nth(1)).locator(".pill")).toHaveText(["Overdue"]);
  await expect(day(cards.nth(1)).locator(".pill")).toHaveClass("pill amber");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=W1-38 and the look's rule for small windows: a person can read the Bills page with its due days and marks, and the questionnaires with a return-by day, with one open and with the form open, on a telephone: nothing is cut off sideways;
// fails_when=at 390 by 844 the document is wider than the window on the Bills page, on the questionnaires' list, with a questionnaire open or with the form open, or the page sends anything but the sign-in;
// no_claim=Chromium only; one size of window; the admin; Work at this size is `zz-waits-first.spec.ts`'s and `zz-work.spec.ts`'s, which read its lines with their first due days.
test("at 390 by 844 the Bills page and the questionnaires fit the window", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  const waiting = waitingBills();
  await page.clock.setFixedTime(noonOf("2025-04-30"));
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // The Bills page, with every row carrying the mark.
  await page.goto(`${under}/bills`);
  await expect(heading(page, "Bills")).toBeVisible();
  await expect(page.locator("table.bills tbody tr")).toHaveCount(
    waiting.length,
  );
  await expect(
    page.locator("table.bills tbody tr td .pill", { hasText: /^Overdue$/ }),
  ).toHaveCount(waiting.length);
  await expectNoSidewaysScroll(page, "the bills");

  // The questionnaires: the list, one opened, and the form.
  await page.goto("/questionnaires");
  await expect(heading(page, "Lender questionnaires")).toBeVisible();
  const rows = main.locator(".questionnaire-table tbody tr");
  await expect(rows.first().locator("td").first().locator(".pill")).toHaveText([
    "Overdue",
  ]);
  await expectNoSidewaysScroll(page, "the questionnaires");
  await rows.first().locator("a.row-link").click();
  await expect(
    main.locator(".questionnaire-detail dl.questionnaire-return"),
  ).toBeVisible();
  await expectNoSidewaysScroll(page, "a questionnaire");
  await main
    .getByRole("button", { name: "Add questionnaire", exact: true })
    .click();
  await expect(
    main.locator(".questionnaire-form").getByLabel("Return by", {
      exact: true,
    }),
  ).toBeVisible();
  await expectNoSidewaysScroll(page, "the form");

  expect(made).toEqual(["POST /api/auth/login"]);
});

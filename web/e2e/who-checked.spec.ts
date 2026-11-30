import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  asOfLine,
  companyName,
  dayBefore,
  dayInWords,
  labelFor,
  monthInWords,
  paymentsMadeBy,
  paymentsSentence,
  utcDayOf,
} from "./who-checked-file";
import { inPattern } from "./zz-names-file";
import { associationPath, watchRequests } from "./zz-staff";

// Who checked and what was sent, in a real browser
// (docs/specs/r1-who-checked-and-what-was-sent.md, R1-34), in the world as
// the browser files meet it when this one runs: after the files that make
// the packets of `assoc-001` and finalize its questionnaire, and before
// every file that only reads. Three of its four tests record something
// that cannot be taken back, so like the files before it this one passes
// once for each database `make check` builds: a review of January's
// reconciliation of the operating account, by an accountant; that the
// latest packet of February was given to the board, twice, and its review
// ratified, by the manager; and that the finalized answer sheet was sent.
// The fourth sends nothing. The review is January's, so that February is
// as every later file reads it: not reviewed, for both accounts.
//
// What a page should say is taken from two places apart from the page:
// the world's own files, read in `who-checked-file.ts`, for a person's
// label, the company's name and the payments a person made; and the
// readings themselves, asked here with the page's session, for a day the
// server stored. No name of the world is written here.
const ASSOCIATION_KEY = "assoc-001";
const ACCOUNTANT_EMAIL = "accountant1@example.com";
const MANAGER_EMAIL = "manager1@example.com";
const JANUARY = "2025-01";
const FEBRUARY = "2025-02";
const WIDE = { width: 1440, height: 960 };
const SMALL = { width: 390, height: 844 };

// The payments of `assoc-001` dated in January 2025 that the first
// accountant made, as the spec states them from the world's files
// (docs/specs/r1-who-checked-and-what-was-sent.md, "Current State").
const PAYMENTS_IN_JANUARY = 21;

// The sentences the pages say of a record, word for word.
const A_PERSONS_WORD_OF_A_PACKET =
  "What stands under Given to the board and under Ratified is what the person named recorded here. The product sent nothing to the board.";
const A_PERSONS_WORD_OF_A_SHEET =
  "What stands here is what the person named recorded. The product sent nothing to the lender.";
const CONFIRM_A_REVIEW =
  "Record that you reviewed this reconciliation? A review cannot be changed or taken back.";

// What stands between two facts of an earlier record.
const BETWEEN = " · ";

// To whom the packet is first said to be given: a made-up text of 200
// characters, the most the field takes, of words a line can break between.
const LONG_TO =
  "Each member of the board of directors, by the address the association holds for that member; and each member of the committee that reads the books with the board before its meetings, by the same list.";
const SHORT_TO = "The five directors";
// To whom the answer sheet is said to be sent: the lender, at a made-up
// address.
const SENT_TO = "Larkmoor Home Loans, lending@example.com";

test.use({ viewport: WIDE });

type Actor = { type: string; id: string | null; label: string | null };

type Reconciliation = {
  reconciliation: { reconciled_at: string; current: boolean } | null;
  review: {
    reconciliation_id: string;
    reconciled_by: Actor;
    reviewed_at: string | null;
    reviewed_by: Actor | null;
    reviewer_payments: number | null;
  } | null;
};

type BankAccount = { id: string; name: string; fund: { code: string } };

type Delivery = {
  given_on: string;
  method: string;
  given_to: string;
  recorded_by: Actor;
  recorded_at: string;
};
type Ratification = {
  ratified_on: string;
  recorded_by: Actor;
  recorded_at: string;
};
type PacketItem = {
  id: string;
  period: { label: string };
  version: number;
  made_at: string;
  deliveries: Delivery[];
  ratifications: Ratification[];
};

type Questionnaire = {
  contact: { name: string | null; email: string | null; phone: string | null };
  status: string;
  answer_sheet: {
    finalized_at: string;
    company_name: string;
    deliveries: {
      sent_on: string;
      method: string;
      sent_to: string;
      recorded_by: Actor;
      recorded_at: string;
    }[];
  } | null;
};

/** Sign in as a staff member of the world; the page is then the
 * associations. */
async function signIn(page: Page, email: string): Promise<void> {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  await page.goto("/signin");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
}

/** What the page's session is answered at an address of the API. */
async function ask<Answer>(page: Page, address: string): Promise<Answer> {
  const response = await page.request.get(address);
  expect(response.status(), address).toBe(200);
  return response.json();
}

/** Every command a page sends, in order, each with the status it was
 * answered with once its answer has come. */
function watchCommands(page: Page): { sent: string[]; answered: string[] } {
  const seen = { sent: [] as string[], answered: [] as string[] };
  const commandOf = (address: string) =>
    /\/api\/commands\/([a-z_]+)$/.exec(new URL(address).pathname)?.[1];
  page.on("request", (request) => {
    const command = commandOf(request.url());
    if (request.method() === "POST" && command) {
      seen.sent.push(command);
    }
  });
  page.on("response", (response) => {
    const command = commandOf(response.url());
    if (response.request().method() === "POST" && command) {
      seen.answered.push(`${command} ${response.status()}`);
    }
  });
  return seen;
}

/** Every time a page asks the shell's count of what waits. */
function watchWaiting(page: Page): string[] {
  const asked: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/work/waiting") {
      asked.push(request.method());
    }
  });
  return asked;
}

function heading(page: Page, name: string, level = 1): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name, exact: true, level });
}

/** The two bank accounts of the association: the one behind the operating
 * cash and the one behind the reserve cash. */
async function bankAccounts(
  page: Page,
  under: string,
): Promise<{ operating: BankAccount; reserve: BankAccount }> {
  const { items } = await ask<{ items: BankAccount[] }>(
    page,
    `/api${under}/bank-accounts`,
  );
  expect(items.map((account) => account.fund.code)).toEqual([
    "operating",
    "reserve",
  ]);
  const [operating, reserve] = items as [BankAccount, BankAccount];
  return { operating, reserve };
}

/** The sum's card of the Bank page. */
function sumCard(page: Page): Locator {
  return page.locator(".bank-page .sum-card");
}

/**
 * The Bank page shows that account and that month, reconciled by the
 * system on the UTC day the reading sends. Returns the reading's answer,
 * asked with the page's session.
 */
async function expectReconciledByTheSystem(
  page: Page,
  account: BankAccount,
  period: string,
): Promise<Reconciliation> {
  const where = `${account.name}, ${period}`;
  await expect(
    page.getByLabel("Account").locator("option:checked"),
    where,
  ).toHaveText(account.name);
  const card = sumCard(page);
  await expect(card.locator(".sheet-line").first(), where).toHaveText(
    asOfLine(period),
  );
  const answer = await ask<Reconciliation>(
    page,
    `/api/bank-accounts/${account.id}/reconciliation?period=${period}`,
  );
  expect(answer.reconciliation?.current, where).toBe(true);
  expect(answer.review?.reconciled_by, where).toEqual({
    type: "system",
    id: null,
    label: null,
  });
  // One pill, "Reconciled", then the day, then who reconciled.
  await expect(card.locator(".reconciliation-state .pill"), where).toHaveText([
    "Reconciled",
  ]);
  await expect(card.locator(".reconciled-on"), where).toHaveText(
    `on ${dayInWords(utcDayOf(answer.reconciliation?.reconciled_at ?? ""))}`,
  );
  await expect(card.locator(".reconciled-by"), where).toHaveText(
    "by The system",
  );
  return answer;
}

/** The Bank page shows that account and that month reconciled by the
 * system and not reviewed, in plain words and no pill. */
async function expectNotReviewed(
  page: Page,
  account: BankAccount,
  period: string,
): Promise<Reconciliation> {
  const where = `${account.name}, ${period}`;
  const answer = await expectReconciledByTheSystem(page, account, period);
  expect(
    [
      answer.review?.reviewed_at,
      answer.review?.reviewed_by,
      answer.review?.reviewer_payments,
    ],
    where,
  ).toEqual([null, null, null]);
  const review = sumCard(page).locator(".review");
  await expect(review.locator(".review-line"), where).toHaveText(
    "Not reviewed",
  );
  await expect(review.locator(".review-line"), where).toHaveClass(
    "review-line",
  );
  await expect(review.locator(".pill"), where).toHaveCount(0);
  await expect(review.locator(".review-payments"), where).toHaveCount(0);
  return answer;
}

/** The document is no wider than the window, on a telephone. */
async function expectNoSidewaysScroll(page: Page, where: string) {
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window, where).toBe(SMALL.width);
  expect(widths.document, where).toBeLessThanOrEqual(widths.window);
}

/** The table of the packets, in `main`. */
function packetsTable(page: Page): Locator {
  return page
    .getByRole("main")
    .getByRole("table", { name: "Board packets", exact: true });
}

/** The card the table of the packets stands in. */
function packetsCard(page: Page): Locator {
  return page
    .getByRole("main")
    .locator(".table-card")
    .filter({
      has: page.getByRole("table", { name: "Board packets", exact: true }),
    });
}

/** The rows of a table's body, each as the texts of its cells. */
function rowTexts(table: Locator): Promise<string[][]> {
  return table
    .locator("tbody tr")
    .evaluateAll((rows) =>
      rows.map((row) =>
        Array.from(row.children).map((cell) => cell.textContent ?? ""),
      ),
    );
}

/** The packets of the association, as the list's reading sends them. */
async function listedPackets(page: Page, under: string): Promise<PacketItem[]> {
  const { items } = await ask<{ items: PacketItem[] }>(
    page,
    `/api${under}/board-packets`,
  );
  return items;
}

/** One packet of the list's reading, by its month and its version. */
function packetOf(
  items: PacketItem[],
  period: string,
  version: number,
): PacketItem {
  const found = items.filter(
    (item) => item.period.label === period && item.version === version,
  );
  expect(found, `${period}, version ${version}`).toHaveLength(1);
  return found[0] as PacketItem;
}

/** The table of the packets is no wider than its card: the card does not
 * scroll sideways, and the table's right edge is inside the card's. */
async function expectTableInsideItsCard(page: Page, where: string) {
  const sizes = await packetsCard(page).evaluate((card) => {
    const table = card.querySelector("table");
    return {
      scrollWidth: card.scrollWidth,
      clientWidth: card.clientWidth,
      cardRight: card.getBoundingClientRect().right,
      tableRight: table?.getBoundingClientRect().right ?? Number.NaN,
    };
  });
  expect(sizes.scrollWidth, where).toBeLessThanOrEqual(sizes.clientWidth);
  expect(sizes.tableRight, where).toBeLessThanOrEqual(sizes.cardRight);
}

/** The finalized questionnaire, opened from the list under "All". Returns
 * its id, from the address it opens at. */
async function openFinalized(page: Page): Promise<string> {
  await page.goto("/questionnaires?status=all");
  await expect(heading(page, "Lender questionnaires")).toBeVisible();
  const finalized = page.locator(".questionnaire-table tbody tr").filter({
    has: page.getByRole("cell", { name: "Finalized", exact: true }),
  });
  await expect(finalized).toHaveCount(1);
  await finalized.getByRole("link").click();
  await expect(page).toHaveURL(/\/questionnaires\/[0-9a-f-]{36}\?status=all$/);
  const id = /\/questionnaires\/([0-9a-f-]{36})/.exec(page.url())?.[1] ?? "";
  await page.locator(".questionnaire-detail .answer-sheet").waitFor();
  return id;
}

// protects=R1-34, the first of the four: in a real browser, against the world the browser files meet, a person who did not reconcile records a review of a reconciliation through the Bank page, after a confirmation, and the page then says who reconciled, who reviewed, on which UTC day, and how many payments of that association dated in that month the reviewer made, a number worked out from the world's own file; the review is January's and the operating account's alone, and nothing that waits is asked again;
// fails_when=the page of the operating account of `assoc-001` for January 2025 does not read "Reconciled", its day, "by The system" and "Not reviewed"; a press of "Record my review" sends a command, or opens no confirmation with the keyboard's place on "Record review"; Cancel sends anything or leaves the keyboard's place elsewhere than on the button; after the confirmation the page does not read "Reviewed by" with the accountant's name and the UTC day of the time the reading sends, or the sentence of the payments with the number the world's file gives; the reserve account of January or an account of February reads anything but "Not reviewed"; the page sent another command than the one review; or `GET /api/work/waiting` was asked more than once since the Bank page was opened;
// no_claim=Chromium only; one association, one accountant; the reading's own count is not read for the sentence, and the number 21 is the spec's, from the world's files; that both buttons are disabled while the command is on its way is the page test's; the test passes once for each database, since a review cannot be taken back.
test("an accountant records a review of January's reconciliation of the operating account, after a confirmation", async ({
  page,
}) => {
  const commands = watchCommands(page);
  const label = labelFor(ACCOUNTANT_EMAIL);
  // The reviewer reads by a name, and not by the address they sign in with.
  expect(label).not.toBe(ACCOUNTANT_EMAIL);
  expect(label).not.toContain("@");
  const payments = paymentsMadeBy(ACCOUNTANT_EMAIL, ASSOCIATION_KEY, JANUARY);
  expect(payments).toBe(PAYMENTS_IN_JANUARY);

  await signIn(page, ACCOUNTANT_EMAIL);
  const under = await associationPath(page);
  const { operating, reserve } = await bankAccounts(page, under);
  const main = page.getByRole("main");

  // The Bank page of the operating account for January 2025. From here on
  // the page is not loaded again: the account and the month are chosen in
  // the page, so the shell is drawn once.
  const waiting = watchWaiting(page);
  await page.goto(`${under}/bank?account=${operating.id}&period=${JANUARY}`);
  await expect(heading(page, "Bank reconciliation")).toBeVisible();
  await expectNotReviewed(page, operating, JANUARY);
  const review = sumCard(page).locator(".review");
  const action = review.locator(".review-action");
  const record = action.getByRole("button", {
    name: "Record my review",
    exact: true,
  });
  const confirm = action.getByRole("button", {
    name: "Record review",
    exact: true,
  });

  // One press sends nothing and opens the confirmation in the button's
  // place, with the keyboard's place on "Record review". Cancel sends
  // nothing and puts the keyboard's place back.
  await record.click();
  await expect(action.locator(".review-confirm p")).toHaveText(
    CONFIRM_A_REVIEW,
  );
  await expect(record).toHaveCount(0);
  await expect(confirm).toBeFocused();
  await action.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(action.locator(".review-confirm")).toHaveCount(0);
  await expect(record).toBeFocused();
  await expect(review.locator(".review-line")).toHaveText("Not reviewed");
  expect(commands.sent).toEqual([]);

  // Pressed again and confirmed: the one command, and the page says who
  // reviewed, on the UTC day of the time the reading sends.
  await record.click();
  await confirm.click();
  await expect(review.locator(".review-line")).toHaveText(/^Reviewed by /);
  const answer = await ask<Reconciliation>(
    page,
    `/api/bank-accounts/${operating.id}/reconciliation?period=${JANUARY}`,
  );
  expect(answer.review?.reviewed_by?.type).toBe("staff");
  expect(answer.review?.reviewed_by?.label).toBe(label);
  const reviewedOn = utcDayOf(answer.review?.reviewed_at ?? "");
  expect(reviewedOn).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  await expect(review.locator(".review-line")).toHaveText(
    `Reviewed by ${label} on ${dayInWords(reviewedOn)}`,
  );
  await expect(review.locator(".pill")).toHaveCount(0);
  // The reviewer's payments: the number the world's file gives.
  await expect(review.locator(".review-payments")).toHaveText(
    paymentsSentence(payments, monthInWords(JANUARY)),
  );
  await expect(review.locator(".review-payments")).toHaveText(
    "The reviewer made 21 payments of this association dated in January 2025.",
  );
  // The line that follows the answer, and no button any more.
  await expect(action.getByRole("status")).toHaveText("Review recorded.");
  await expect(action.getByRole("alert")).toHaveCount(0);
  await expect(action.getByRole("button")).toHaveCount(0);
  // Who reconciled is as it was.
  await expect(sumCard(page).locator(".reconciled-by")).toHaveText(
    "by The system",
  );

  // The reserve account of January, and both accounts of February: not
  // reviewed, each offering this person the button, which is not pressed.
  await page.getByLabel("Account").selectOption({ label: reserve.name });
  await expectNotReviewed(page, reserve, JANUARY);
  await expect(record).toBeVisible();
  await main.getByRole("link", { name: "Next month", exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`period=${FEBRUARY}$`));
  await expectNotReviewed(page, reserve, FEBRUARY);
  await expect(record).toBeVisible();
  await page.getByLabel("Account").selectOption({ label: operating.name });
  await expectNotReviewed(page, operating, FEBRUARY);
  await expect(record).toBeVisible();

  // One command was sent and carried out, and the shell's count was asked
  // once, when the shell was drawn.
  expect(commands.sent).toEqual(["review_bank_reconciliation"]);
  expect(commands.answered).toEqual(["review_bank_reconciliation 200"]);
  expect(waiting).toEqual(["GET"]);
});

// protects=R1-34, the second: in a real browser the manager records through the Board packets page that the latest packet of February was given to the board, records it again another way, which then stands with the first under it as an earlier record, is refused a day before the packet was made, and records that the board's review was ratified; the page says under its table that a record is a person's word and that the product sent nothing; at 1440 by 960 the table is no wider than its card with a text of 200 characters in a cell, as the record that stands and then as an earlier record, and the row's two buttons are in view; the other rows, the page's order and the packet's own page are as they were;
// fails_when=a packet's row does not read "Not given" and "Not ratified" at first, or the line under the table is missing or stands elsewhere than under the table in its card; a form does not open in that card under the line with its heading of level 2, the packet's name and the keyboard's place in its first field; "Make a packet" or a row's button is not disabled while a form of a record is open, or a row's button is drawn while the form "Make a packet" is open; the cell does not show the record that stands with "Recorded by", the manager's label and the UTC day of the time the reading sends, or does not mark the first as an earlier record; the table is wider than its card or a button of the row is out of view; a day before the packet was made is not refused in words; a row of version 2, of version 1 or of January changed, the table has another number of rows than four, or the list of what boards commonly review is not last; the label "Month" finds a field while the forms are shut or while the form "Given to the board" is open; the packet's own page holds "Given to the board", "Ratified by the board" or "The five directors", on a screen or under print media; or the page sent anything but three commands that were carried out and one that was refused;
// no_claim=Chromium only; one size of window; a text of 200 characters of words, and none of 100 characters with no space; print is read in what a browser computes under print media, not on paper; the test passes once for each database, since a record cannot be taken back.
test("the manager records that the latest packet was given to the board, twice, and ratified, and the table stays inside its card", async ({
  page,
}) => {
  const commands = watchCommands(page);
  const label = labelFor(MANAGER_EMAIL);
  expect(LONG_TO).toHaveLength(200);
  expect(LONG_TO).not.toContain(SHORT_TO);

  await signIn(page, MANAGER_EMAIL);
  const under = await associationPath(page);
  const main = page.getByRole("main");
  await page.goto(`${under}/board-packets`);
  await expect(heading(page, "Board packets")).toBeVisible();
  const table = packetsTable(page);
  const card = packetsCard(page);
  const rows = table.locator("tbody tr");
  const form = card.locator("form.signoff-form");
  const month = () => main.getByLabel("Month");

  // Four rows, each a packet: versions 3, 2 and 1 of February, and
  // January's. Each reads "Not given" and "Not ratified", in plain words.
  await expect(rows).toHaveCount(4);
  await expect(table.getByRole("columnheader")).toHaveText([
    "Month",
    "Version",
    "Made",
    "By",
    "Note",
    "Given to the board",
    "Ratified",
  ]);
  const before = await rowTexts(table);
  expect(before.map((cells) => cells.slice(0, 2))).toEqual([
    ["February 2025", "3"],
    ["February 2025", "2"],
    ["February 2025", "1"],
    ["January 2025", "1"],
  ]);
  await expect(table.locator("td.signoff-cell .signoff-none")).toHaveText([
    "Not given",
    "Not ratified",
    "Not given",
    "Not ratified",
    "Not given",
    "Not ratified",
    "Not given",
    "Not ratified",
  ]);
  await expect(table.locator(".pill")).toHaveCount(0);
  // Under the table, in its card: what a record is, and that the product
  // sent nothing to the board. No form is open.
  const note = card.locator("p.signoff-note");
  await expect(note).toHaveText(A_PERSONS_WORD_OF_A_PACKET);
  const inTheCard = () =>
    card.evaluate((element) =>
      Array.from(element.children).map(
        (child) => `${child.tagName.toLowerCase()}.${child.className}`,
      ),
    );
  expect(await inTheCard()).toEqual(["table.packets", "p.signoff-note"]);
  await expect(form).toHaveCount(0);
  await expect(month()).toHaveCount(0);
  // While the form "Make a packet" is open no row's button is drawn, so
  // that one form of the page is open at a time, and the label "Month"
  // finds that form's field alone. It is cancelled, which sends nothing,
  // and the rows' eight buttons stand again.
  const makeAPacket = main.getByRole("button", {
    name: "Make a packet",
    exact: true,
  });
  await expect(table.getByRole("button")).toHaveCount(8);
  await makeAPacket.click();
  await expect(month()).toHaveCount(1);
  expect(
    await month().evaluate((field) => field.closest("form")?.className),
  ).toBe("packet-form");
  await expect(table.getByRole("button")).toHaveCount(0);
  await main.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(month()).toHaveCount(0);
  await expect(table.getByRole("button")).toHaveCount(8);

  // Version 3 of February: its row, its two buttons, each named for its
  // packet, and the UTC day it was made, as the list's reading gives it.
  const latest = rows.nth(0);
  const given = latest.locator("td").nth(5);
  const ratified = latest.locator("td").nth(6);
  const recordGiven = latest.getByRole("button", {
    name: "Record given, February 2025, version 3",
    exact: true,
  });
  const recordRatified = latest.getByRole("button", {
    name: "Record ratified, February 2025, version 3",
    exact: true,
  });
  await expect(recordGiven).toHaveText("Record given");
  await expect(recordRatified).toHaveText("Record ratified");
  const madeOn = utcDayOf(
    packetOf(await listedPackets(page, under), FEBRUARY, 3).made_at,
  );
  expect(madeOn).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  await expect(makeAPacket).toBeEnabled();

  // The form "Given to the board": in the table's card, under the table
  // and its line, with a heading of level 2, the packet's name and the
  // keyboard's place in its first field. The heading has the words of its
  // column's header, so each is found by its role. While it is open "Make
  // a packet" stays where it is and is disabled, as every row's button
  // is, and the label "Month" still finds nothing.
  await recordGiven.click();
  await expect(form).toBeVisible();
  expect(await inTheCard()).toEqual([
    "table.packets",
    "p.signoff-note",
    "form.signoff-form",
  ]);
  await expect(form.getByRole("heading", { level: 2 })).toHaveText(
    "Given to the board",
  );
  await expect(
    table.getByRole("columnheader", {
      name: "Given to the board",
      exact: true,
    }),
  ).toHaveCount(1);
  await expect(form.locator(".signoff-form-of")).toHaveText(
    "February 2025, version 3",
  );
  const givenOn = form.getByLabel("Given on", { exact: true });
  const how = form.getByRole("combobox");
  const givenTo = form.getByLabel("Given to", { exact: true });
  await expect(givenOn).toBeFocused();
  await expect(givenOn).toHaveValue("");
  await expect(how.locator("option")).toHaveText([
    "By email",
    "At a meeting",
    "Through the portal",
    "On paper",
  ]);
  await expect(makeAPacket).toBeVisible();
  await expect(makeAPacket).toBeDisabled();
  expect(
    await table
      .getByRole("button")
      .evaluateAll((buttons) =>
        buttons.map((button) => (button as HTMLButtonElement).disabled),
      ),
  ).toEqual([true, true, true, true, true, true, true, true]);
  await expect(month()).toHaveCount(0);

  // Given on the day the packet was made, by email, to a text of 200
  // characters. The form closes, a line says "Recorded.", and the cell
  // shows the record in three lines, with who recorded it and the UTC day
  // of the time the reading sends.
  await givenOn.fill(madeOn);
  await how.selectOption({ label: "By email" });
  await givenTo.fill(LONG_TO);
  await form.getByRole("button", { name: "Record", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(card.locator("p.signoff-message")).toHaveText("Recorded.");
  const first = packetOf(await listedPackets(page, under), FEBRUARY, 3)
    .deliveries[0] as Delivery;
  expect([first.given_on, first.method, first.given_to]).toEqual([
    madeOn,
    "email",
    LONG_TO,
  ]);
  const firstBy = `Recorded by ${label} on ${dayInWords(utcDayOf(first.recorded_at))}`;
  await expect(given.locator(".signoff-record p")).toHaveText([
    dayInWords(madeOn),
    `By email, to ${LONG_TO}`,
    firstBy,
  ]);
  await expect(given.locator(".signoff-earlier")).toHaveCount(0);
  await expect(given.locator(".signoff-none")).toHaveCount(0);
  // With that text standing in the cell, the table is no wider than its
  // card, and the row's two buttons are in view.
  await expectTableInsideItsCard(page, "200 characters in the record");
  for (const button of [recordGiven, recordRatified]) {
    await button.scrollIntoViewIfNeeded();
    await expect(button).toBeInViewport({ ratio: 1 });
  }

  // Recorded again, at a meeting, to "The five directors": the second
  // stands, and the first is marked as an earlier record under it.
  await recordGiven.click();
  await expect(givenOn).toBeFocused();
  await givenOn.fill(madeOn);
  await how.selectOption({ label: "At a meeting" });
  await givenTo.fill(SHORT_TO);
  await form.getByRole("button", { name: "Record", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(given.locator(".signoff-record p").nth(1)).toHaveText(
    `At a meeting, to ${SHORT_TO}`,
  );
  const second = packetOf(await listedPackets(page, under), FEBRUARY, 3)
    .deliveries[0] as Delivery;
  expect([second.method, second.given_to]).toEqual(["meeting", SHORT_TO]);
  await expect(given.locator(".signoff-record p")).toHaveText([
    dayInWords(madeOn),
    `At a meeting, to ${SHORT_TO}`,
    `Recorded by ${label} on ${dayInWords(utcDayOf(second.recorded_at))}`,
  ]);
  await expect(given.locator(".signoff-earlier")).toHaveText([
    [
      `Earlier record: ${dayInWords(madeOn)}`,
      `By email, to ${LONG_TO}`,
      firstBy,
    ].join(BETWEEN),
  ]);
  // The text of 200 characters stands under the record now, and the table
  // is still no wider than its card.
  await expectTableInsideItsCard(page, "200 characters in an earlier record");
  for (const button of [recordGiven, recordRatified]) {
    await button.scrollIntoViewIfNeeded();
    await expect(button).toBeInViewport({ ratio: 1 });
  }

  // A day before the packet was made is refused, in words, and the form
  // stays. Cancel closes it and puts the keyboard's place on the row's
  // button.
  await recordGiven.click();
  await givenOn.fill(dayBefore(madeOn));
  await givenTo.fill(SHORT_TO);
  await form.getByRole("button", { name: "Record", exact: true }).click();
  await expect(form.getByRole("alert")).toHaveText(
    "That day is before the packet was made.",
  );
  await expect(form).toBeVisible();
  await expect(given.locator(".signoff-earlier")).toHaveCount(1);
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(recordGiven).toBeFocused();

  // The ratification, on the same day: its own form, with one field.
  await expect(ratified.locator(".signoff-none")).toHaveText("Not ratified");
  await recordRatified.click();
  await expect(form.getByRole("heading", { level: 2 })).toHaveText(
    "Ratified by the board",
  );
  await expect(form.locator(".signoff-form-of")).toHaveText(
    "February 2025, version 3",
  );
  const dayOfTheMeeting = form.getByLabel("Day of the meeting", {
    exact: true,
  });
  await expect(dayOfTheMeeting).toBeFocused();
  await expect(form.locator("input, select")).toHaveCount(1);
  await dayOfTheMeeting.fill(madeOn);
  await form.getByRole("button", { name: "Record", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(ratified.locator(".signoff-record p").first()).toHaveText(
    dayInWords(madeOn),
  );
  const ratification = packetOf(await listedPackets(page, under), FEBRUARY, 3)
    .ratifications[0] as Ratification;
  expect(ratification.ratified_on).toBe(madeOn);
  await expect(ratified.locator(".signoff-record p")).toHaveText([
    dayInWords(madeOn),
    `Recorded by ${label} on ${dayInWords(utcDayOf(ratification.recorded_at))}`,
  ]);
  await expect(ratified.locator(".signoff-earlier")).toHaveCount(0);
  await expect(table.locator(".pill")).toHaveCount(0);

  // The rows of versions 2 and 1 and of January are as they were, the
  // table still has four rows, the line still stands under it, the list
  // of what boards commonly review is still last, and with the forms shut
  // the label "Month" finds nothing.
  await expect(rows).toHaveCount(4);
  expect((await rowTexts(table)).slice(1)).toEqual(before.slice(1));
  await expect(note).toHaveText(A_PERSONS_WORD_OF_A_PACKET);
  const list = main.getByRole("region", {
    name: "What boards commonly review",
    exact: true,
  });
  await expect(list).toBeVisible();
  expect(
    await list.evaluate(
      (section) => section.parentElement?.lastElementChild === section,
    ),
  ).toBe(true);
  await expect(month()).toHaveCount(0);

  // Version 3 itself says nothing of either record, on a screen and under
  // print media: a packet's own page is as it was.
  await latest
    .getByRole("link", { name: "February 2025", exact: true })
    .click();
  await expect(page).toHaveURL(
    /\/associations\/[0-9a-f-]{36}\/board-packets\/[0-9a-f-]{36}$/,
  );
  const packet = page.locator(".board-packet");
  await expect(
    packet
      .locator(".packet-cover")
      .getByText("Version 3 of 3", { exact: true }),
  ).toBeVisible();
  for (const media of ["screen", "print"] as const) {
    await page.emulateMedia({ media });
    for (const words of [
      "Given to the board",
      "Ratified by the board",
      SHORT_TO,
    ]) {
      await expect(main, `${media}: ${words}`).not.toContainText(words);
    }
  }
  await page.emulateMedia({ media: "screen" });

  // Three commands were carried out and one was refused.
  expect(commands.sent).toEqual([
    "record_packet_given",
    "record_packet_given",
    "record_packet_given",
    "record_packet_ratified",
  ]);
  expect(commands.answered).toEqual([
    "record_packet_given 200",
    "record_packet_given 200",
    "record_packet_given 409",
    "record_packet_ratified 200",
  ]);
});

// protects=R1-34, the third: in a real browser the finalized answer sheet ends in the block that names who prepared it, the manager's label, the company's name as the world's file gives it and the UTC day the sheet was finalized; under the button "Print" the page says that a record is a person's word and that the product sent nothing to the lender, and "Not sent"; the manager records that the sheet was sent, through a form whose text of to whom starts empty for a questionnaire that came with no contact; and on paper the block is printed with the sheet and the record is not;
// fails_when=the block is missing, stands outside the sheet or is not its last part, or one of its four lines differs; `div.sheet-sent` does not stand after the button "Print" with its heading of level 3, the sentence and "Not sent"; the form does not open with the keyboard's place in "Sent on", or "Sent to" does not start empty; the record does not read the day, "By email, to" the text and "Recorded by" the manager's label on the UTC day of the time the reading sends; under print media the block is hidden, or `div.sheet-sent` or its button is shown; or the page sent anything but the one command;
// no_claim=Chromium only; one questionnaire, which came with no contact, so a text that starts from a contact is the page test's; print is read in what a browser computes under print media, not on paper; the test passes once for each database, since a record cannot be taken back.
test("the manager reads who prepared the finalized answer sheet and records that it was sent", async ({
  page,
}) => {
  const commands = watchCommands(page);
  const label = labelFor(MANAGER_EMAIL);

  await signIn(page, MANAGER_EMAIL);
  const id = await openFinalized(page);
  const address = `/api/lender-questionnaires/${id}`;
  const detail = page.locator(".questionnaire-detail");
  const sheet = detail.locator(".answer-sheet");
  const finalized = await ask<Questionnaire>(page, address);
  expect(finalized.status).toBe("finalized");
  // The questionnaire came with no contact, and nothing is recorded yet.
  expect(finalized.contact).toEqual({ name: null, email: null, phone: null });
  expect(finalized.answer_sheet?.deliveries).toEqual([]);
  const finalizedOn = utcDayOf(finalized.answer_sheet?.finalized_at ?? "");
  expect(finalizedOn).toMatch(/^\d{4}-\d{2}-\d{2}$/);

  // The sheet ends in the block: who prepared it, the company's name as
  // the world's file gives it, and the UTC day it was finalized.
  const block = sheet.locator("div.preparer");
  await expect(
    block.getByRole("heading", { name: "Prepared by", exact: true, level: 3 }),
  ).toBeVisible();
  expect(companyName()).toBeTruthy();
  await expect(block.locator("p")).toHaveText([
    label,
    companyName(),
    `Completed on ${dayInWords(finalizedOn)}`,
  ]);
  expect(
    await sheet.evaluate(
      (element) => element.lastElementChild?.className === "preparer",
    ),
  ).toBe(true);
  await expect(sheet.locator(".answer")).toHaveCount(5);

  // After the button "Print", outside the sheet: the record that it was
  // sent, with the line that says what a record is, and "Not sent".
  const print = detail.getByRole("button", { name: "Print", exact: true });
  const sent = detail.locator("div.sheet-sent");
  expect(
    await print.evaluate(
      (button) => button.nextElementSibling?.className === "sheet-sent",
    ),
  ).toBe(true);
  await expect(sheet.locator(".sheet-sent")).toHaveCount(0);
  await expect(
    sent.getByRole("heading", {
      name: "Sent to the lender",
      exact: true,
      level: 3,
    }),
  ).toBeVisible();
  await expect(sent.locator("p.signoff-note")).toHaveText(
    A_PERSONS_WORD_OF_A_SHEET,
  );
  await expect(sent.locator("p.signoff-none")).toHaveText("Not sent");
  await expect(sent.locator(".pill")).toHaveCount(0);
  await expect(detail.getByRole("button")).toHaveText([
    "Print",
    "Record that it was sent",
  ]);

  // The form opens in the button's place, with the keyboard's place in
  // its first field, and "Sent to" starts empty: no contact came.
  const open = sent.getByRole("button", {
    name: "Record that it was sent",
    exact: true,
  });
  const form = sent.locator("form.signoff-form");
  await open.click();
  await expect(form).toBeVisible();
  await expect(open).toHaveCount(0);
  const sentOn = form.getByLabel("Sent on", { exact: true });
  const how = form.getByRole("combobox");
  const sentTo = form.getByLabel("Sent to", { exact: true });
  await expect(sentOn).toBeFocused();
  await expect(sentOn).toHaveValue("");
  await expect(sentTo).toHaveValue("");
  await expect(how.locator("option")).toHaveText([
    "By email",
    "Through the lender's portal",
    "By fax",
    "By mail",
  ]);

  // Sent on the day the sheet was finalized, by email, to the lender.
  await sentOn.fill(finalizedOn);
  await how.selectOption({ label: "By email" });
  await sentTo.fill(SENT_TO);
  await form.getByRole("button", { name: "Record", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(sent.locator(".signoff-record")).toBeVisible();
  const recorded = (await ask<Questionnaire>(page, address)).answer_sheet
    ?.deliveries;
  expect(recorded).toHaveLength(1);
  expect([
    recorded?.[0]?.sent_on,
    recorded?.[0]?.method,
    recorded?.[0]?.sent_to,
  ]).toEqual([finalizedOn, "email", SENT_TO]);
  await expect(sent.locator(".signoff-record p")).toHaveText([
    dayInWords(finalizedOn),
    `By email, to ${SENT_TO}`,
    `Recorded by ${label} on ${dayInWords(utcDayOf(recorded?.[0]?.recorded_at ?? ""))}`,
  ]);
  await expect(sent.locator(".signoff-none")).toHaveCount(0);
  await expect(sent.locator(".signoff-earlier")).toHaveCount(0);
  await expect(sent.getByRole("status")).toHaveText("Recorded.");
  await expect(open).toBeFocused();
  // The sentence still stands, and the sheet is as it was.
  await expect(sent.locator("p.signoff-note")).toHaveText(
    A_PERSONS_WORD_OF_A_SHEET,
  );
  await expect(block.locator("p")).toHaveText([
    label,
    companyName(),
    `Completed on ${dayInWords(finalizedOn)}`,
  ]);

  // On paper the block is printed with the sheet, and the record and its
  // button are not: the sheet is printed to be sent.
  await page.emulateMedia({ media: "print" });
  await expect(block).toBeVisible();
  await expect(sheet.locator("div.preparer")).toHaveCount(1);
  for (const line of await block.locator("h3, p").all()) {
    await expect(line).toBeVisible();
  }
  await expect(sent).toBeHidden();
  await expect(detail.locator(".sheet-sent button")).toBeHidden();
  await page.emulateMedia({ media: "screen" });
  await expect(sent).toBeVisible();
  await expect(open).toBeVisible();

  // One command was sent, and carried out.
  expect(commands.sent).toEqual(["record_answer_sheet_sent"]);
  expect(commands.answered).toEqual(["record_answer_sheet_sent 200"]);
});

// protects=R1-34, the fourth, and the look's rule for small windows: on a telephone a person can read each of the three pages as the three tests above left them, and open the confirmation of a review and the form of a record on each: the document is no wider than the window with nothing open and with the Bank page's confirmation, the form "Given to the board" and the form of the sheet's record open; the sum's card does not scroll; the form "Given to the board" itself stands inside the window; and none of it sends a command, so February stays not reviewed;
// fails_when=at 390 by 844 the document is wider than the window on the Bank page, the Board packets page or the finalized questionnaire, with nothing open or with its confirmation or its form open; the sum's card scrolls sideways; the box of the form "Given to the board", or of a field or a button of it, has its left edge before 0 or its right edge past 390; the Bank page of the operating account for February does not read "by The system" and "Not reviewed" or offers no "Record my review"; a page does not show what the earlier tests left; or the test sent anything but its sign-in;
// no_claim=Chromium only; one size of window; the manager; the form of a record stands in the table's card, which scrolls sideways, so the form's own box is read where the page leaves it once the keyboard's place is in the form's first field, and not after a person has scrolled the card again; what the tests above recorded must be there, so this test passes only after them.
test("at 390 by 844 the three pages fit the window, also with the confirmation or a form of a record open, and nothing is sent", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  await signIn(page, MANAGER_EMAIL);
  const under = await associationPath(page);
  const { operating } = await bankAccounts(page, under);
  const main = page.getByRole("main");
  const cardFits = () =>
    sumCard(page).evaluate((card) => card.scrollWidth <= card.clientWidth);

  // The Bank page of the operating account for January, as the first test
  // left it: reviewed, with the reviewer's payments.
  await page.goto(`${under}/bank?account=${operating.id}&period=${JANUARY}`);
  await expect(heading(page, "Bank reconciliation")).toBeVisible();
  const review = sumCard(page).locator(".review");
  await expect(review.locator(".review-line")).toHaveText(
    new RegExp(`^Reviewed by ${inPattern(labelFor(ACCOUNTANT_EMAIL))} on `),
  );
  await expect(review.locator(".review-payments")).toBeVisible();
  await expectNoSidewaysScroll(page, "the bank page, January, reviewed");
  expect(await cardFits(), "the sum's card, January").toBe(true);

  // The same account for February, which the system reconciled and nobody
  // reviewed: with the confirmation open the document is still no wider
  // than the window and the sum's card does not scroll. It is cancelled.
  await page.goto(`${under}/bank?account=${operating.id}&period=${FEBRUARY}`);
  await expect(heading(page, "Bank reconciliation")).toBeVisible();
  await expectNotReviewed(page, operating, FEBRUARY);
  await expectNoSidewaysScroll(page, "the bank page, February");
  expect(await cardFits(), "the sum's card, February").toBe(true);
  const action = review.locator(".review-action");
  await action
    .getByRole("button", { name: "Record my review", exact: true })
    .click();
  await expect(action.locator(".review-confirm p")).toHaveText(
    CONFIRM_A_REVIEW,
  );
  await expect(
    action.getByRole("button", { name: "Record review", exact: true }),
  ).toBeVisible();
  await expectNoSidewaysScroll(page, "the bank page, the confirmation open");
  expect(await cardFits(), "the sum's card, the confirmation open").toBe(true);
  await action.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(action.locator(".review-confirm")).toHaveCount(0);
  await expect(review.locator(".review-line")).toHaveText("Not reviewed");

  // The Board packets page, as the second test left it: the latest packet
  // given, with an earlier record, and ratified.
  await page.goto(`${under}/board-packets`);
  await expect(heading(page, "Board packets")).toBeVisible();
  const table = packetsTable(page);
  const card = packetsCard(page);
  await expect(table.locator("tbody tr")).toHaveCount(4);
  await expect(table.locator(".signoff-earlier")).toHaveCount(1);
  await expect(table.locator(".signoff-record")).toHaveCount(2);
  await expect(card.locator("p.signoff-note")).toHaveText(
    A_PERSONS_WORD_OF_A_PACKET,
  );
  await expectNoSidewaysScroll(page, "the board packets");
  // The form "Given to the board" for version 2. The table scrolls inside
  // its card, and so does the form that stands in that card: a form that
  // is too wide would not widen the document. So the form's own box is
  // held to the window, as the page leaves it once the form is open.
  await table
    .getByRole("button", {
      name: "Record given, February 2025, version 2",
      exact: true,
    })
    .click();
  const form = card.locator("form.signoff-form");
  await expect(form).toBeVisible();
  await expect(form.getByRole("heading", { level: 2 })).toHaveText(
    "Given to the board",
  );
  await expect(form.locator(".signoff-form-of")).toHaveText(
    "February 2025, version 2",
  );
  await expect(form.getByLabel("Given on", { exact: true })).toBeFocused();
  await expectNoSidewaysScroll(page, "the board packets, the form open");
  // The row's button stands at the far end of the table, so the card was
  // scrolled to press it; the keyboard's place in the form's first field
  // brings the card back, and the form with it, so the form's box is read
  // where the page leaves it.
  const box = await form.evaluate((element) => {
    const rect = element.getBoundingClientRect();
    return { left: rect.left, right: rect.right };
  });
  expect(box.left, "the form's left edge").toBeGreaterThanOrEqual(0);
  expect(box.right, "the form's right edge").toBeLessThanOrEqual(SMALL.width);
  // Every field and both buttons of the form stand inside the window too.
  for (const part of await form.locator("input, select, button").all()) {
    const edges = await part.evaluate((element) => {
      const rect = element.getBoundingClientRect();
      return { left: rect.left, right: rect.right };
    });
    expect(edges.left, "a field's left edge").toBeGreaterThanOrEqual(0);
    expect(edges.right, "a field's right edge").toBeLessThanOrEqual(
      SMALL.width,
    );
  }
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);

  // The finalized questionnaire, as the third test left it: the block, and
  // the record that the sheet was sent. With the form of the record open
  // the document is still no wider than the window. It is cancelled.
  await openFinalized(page);
  const detail = page.locator(".questionnaire-detail");
  const sent = detail.locator("div.sheet-sent");
  await expect(detail.locator(".answer-sheet div.preparer")).toBeVisible();
  await expect(sent.locator(".signoff-record p").nth(1)).toHaveText(
    `By email, to ${SENT_TO}`,
  );
  await expectNoSidewaysScroll(page, "the finalized questionnaire");
  await sent
    .getByRole("button", { name: "Record that it was sent", exact: true })
    .click();
  const sentForm = sent.locator("form.signoff-form");
  await expect(sentForm).toBeVisible();
  await expect(sentForm.getByLabel("Sent on", { exact: true })).toBeFocused();
  await expectNoSidewaysScroll(page, "the questionnaire, the form open");
  const sentBox = await sentForm.evaluate((element) => {
    const rect = element.getBoundingClientRect();
    return { left: rect.left, right: rect.right };
  });
  expect(sentBox.left, "the sheet's form, left").toBeGreaterThanOrEqual(0);
  expect(sentBox.right, "the sheet's form, right").toBeLessThanOrEqual(
    SMALL.width,
  );
  await sentForm.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(sentForm).toHaveCount(0);
  await expect(sent.getByRole("alert")).toHaveCount(0);
  await expect(main.locator("div.sheet-sent")).toHaveCount(1);

  // Nothing was sent but the sign-in: no command, and February stays not
  // reviewed.
  expect(made).toEqual(["POST /api/auth/login"]);
});

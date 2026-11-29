import { readFileSync } from "node:fs";
import {
  expect,
  type Locator,
  type Page,
  type Request,
  test,
} from "@playwright/test";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";

// The board's monthly list in the world as `make check` leaves it
// (docs/specs/b1-the-boards-monthly-list.md, B1-20 to B1-25): the check
// register and the general ledger of February 2025, a table taken away as
// a file, and the list of what boards commonly review on the Board packets
// page. The file runs after those that change the world, as the admin,
// reads `assoc-001` alone and issues no command.
//
// What the pages should hold is taken from places apart from the pages:
// the files the world was replayed from, which the `e2e` service sees at
// /repo, for what was paid, moved, charged by the bank and billed; and the
// trial balance's endpoint, asked here with the admin's session, for what
// the books say. A file the page makes is written here a second time, by a
// writer of this file's own.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
const PERIOD = "2025-02";
const WIDE = { width: 1440, height: 960 };
const SMALL = { width: 390, height: 844 };
const DASH = "–";
const LIST = "What boards commonly review";

type WorldEvent = {
  type: string;
  date: string;
  association: string;
  account?: "operating" | "reserve";
  fund?: "operating" | "reserve";
  amount_cents?: number;
  reserve_cents?: number;
  method?: "check" | "ach";
  check_number?: number | null;
  reference?: string | null;
  invoice_number?: string;
  vendor?: string;
  description?: string;
  kind?: string;
};

/** Every event of the association in the world's file, in the file's
 * order. */
function worldEvents(): WorldEvent[] {
  return (
    readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8")
      .split("\n")
      // An event of the association has its key in the line.
      .filter((line) => line.includes(`"${ASSOCIATION_KEY}"`))
      .map((line): WorldEvent => JSON.parse(line))
      .filter((event) => event.association === ASSOCIATION_KEY)
  );
}

/** The events of one type dated in the month: dates are written
 * YYYY-MM-DD, so a day of the month begins with the month. */
function inTheMonth(events: WorldEvent[], type: string): WorldEvent[] {
  return events.filter(
    (event) => event.type === type && event.date.startsWith(`${PERIOD}-`),
  );
}

function sumOf(events: WorldEvent[]): number {
  return events.reduce((total, event) => total + (event.amount_cents ?? 0), 0);
}

/** The names of the world's vendors, by their keys. */
function vendorNames(): Map<string, string> {
  const world = JSON.parse(readFileSync(`${WORLD_DIR}/world.json`, "utf8"));
  return new Map(
    world.vendors.map((vendor: { key: string; name: string }) => [
      vendor.key,
      vendor.name,
    ]),
  );
}

/** One row of the check register, as the world's files give it. */
type Paid = {
  day: string;
  paidBy: string;
  number: string;
  paidTo: string;
  invoice: string;
  what: string;
  cents: number;
};

/**
 * What left one cash account of the association in the month, by the
 * world's files alone: the payments to vendors issued from it, each with
 * its vendor's name and its invoice's description, and, for the operating
 * account, the transfer to reserve and the bank's fee. Oldest first; the
 * order within a day is not the files' to say.
 */
function registerSays(account: "operating" | "reserve"): Paid[] {
  const events = worldEvents();
  const names = vendorNames();
  const descriptions = new Map(
    events
      .filter((event) => event.type === "vendor_invoice_received")
      .map((event) => [event.invoice_number ?? "", event.description ?? ""]),
  );
  const rows: Paid[] = inTheMonth(events, "vendor_payment_issued")
    .filter((event) => event.account === account)
    .map((event) => ({
      day: event.date,
      paidBy: event.method === "check" ? "Check" : "Bank transfer",
      number:
        event.method === "check"
          ? String(event.check_number)
          : (event.reference ?? ""),
      paidTo: names.get(event.vendor ?? "") ?? "",
      invoice: event.invoice_number ?? "",
      what: descriptions.get(event.invoice_number ?? "") ?? "",
      cents: event.amount_cents ?? Number.NaN,
    }));
  if (account === "operating") {
    for (const moved of inTheMonth(events, "reserve_transfer")) {
      rows.push({
        day: moved.date,
        paidBy: "Transfer between funds",
        number: "",
        paidTo: "",
        invoice: "",
        // The memo the ledger's command gives a transfer.
        what: "Transfer to reserve",
        cents: moved.amount_cents ?? Number.NaN,
      });
    }
    for (const fee of inTheMonth(events, "bank_transaction").filter(
      (event) => event.kind === "fee" && event.account === "operating",
    )) {
      rows.push({
        day: fee.date,
        paidBy: "Bank fee",
        number: "",
        paidTo: "",
        invoice: "",
        what: fee.description ?? "",
        cents: fee.amount_cents ?? Number.NaN,
      });
    }
  }
  for (const row of rows) {
    expect(row.paidTo === "", row.invoice).toBe(row.invoice === "");
    expect(row.what, row.invoice).not.toBe("");
    expect(Number.isSafeInteger(row.cents), row.invoice).toBe(true);
  }
  return rows.sort((left, right) => (left.day < right.day ? -1 : 1));
}

/** Whole cents as a table of the money pages writes them: "1,234.56", a
 * zero as a dash. The digits are set from the integer's own decimal
 * form. */
function tableText(cents: number): string {
  if (cents === 0) {
    return DASH;
  }
  const digits = String(Math.abs(cents)).padStart(3, "0");
  const whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const text = `${whole}.${digits.slice(-2)}`;
  return cents < 0 ? `(${text})` : text;
}

/** Whole cents as a file holds them: a plain number with two decimals. */
function plainText(cents: number): string {
  const digits = String(Math.abs(cents)).padStart(3, "0");
  return `${cents < 0 ? "-" : ""}${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

/** Whole cents from a figure of a table, an empty cell and a dash being
 * nothing. */
function centsOf(text: string): number {
  if (text === DASH || text === "") {
    return 0;
  }
  expect(text).toMatch(/^\d{1,3}(,\d{3})*\.\d{2}$/);
  return Number(text.replace(/[,.]/g, ""));
}

/** A balance as the general ledger writes one: the figure and its side,
 * and the dash alone for nothing. */
function balanceText(debitCents: number, creditCents: number): string {
  if (debitCents !== 0) {
    return `${tableText(debitCents)} Dr`;
  }
  return creditCents !== 0 ? `${tableText(creditCents)} Cr` : DASH;
}

// The short names of the months, as a day in words has them.
const MONTH_NAMES = [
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

/** A stored day in words: "2025-02-01" is "Feb 1, 2025". */
function dayWords(day: string): string {
  const [year = "", month = "", date = ""] = day.split("-");
  return `${MONTH_NAMES[Number(month) - 1]} ${Number(date)}, ${year}`;
}

function heading(page: Page, name: string, level = 1): Locator {
  return page.getByRole("heading", { name, exact: true, level });
}

/** The section of a fund or of a cash account: the region its heading
 * names. */
function sectionOf(page: Page, name: string): Locator {
  return page.getByRole("main").getByRole("region", { name, exact: true });
}

/** The rows of a table's body and foot, as the texts of their cells. */
function rowsOf(table: Locator): Promise<string[][]> {
  return table.evaluate((element) =>
    Array.from(element.querySelectorAll("tbody tr, tfoot tr"), (row) =>
      Array.from(row.children, (cell) => cell.textContent ?? ""),
    ),
  );
}

/** What the admin's session is answered at an address of the API. */
async function ask<Answer>(page: Page, address: string): Promise<Answer> {
  const response = await page.request.get(address);
  expect(response.status(), address).toBe(200);
  return response.json();
}

/** The header above the tabs shows the association's name. */
async function expectUnderTheHeader(page: Page, where: string) {
  await expect(
    page
      .getByRole("region", { name: "Association in view", exact: true })
      .getByRole("heading", {
        name: associationName(),
        exact: true,
        level: 2,
      }),
    where,
  ).toBeVisible();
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

type BankAccount = {
  id: string;
  name: string;
  account: { code: string; name: string };
  fund: { code: string; name: string };
};

/** The association's two bank accounts, the operating fund's first. */
async function bankAccounts(page: Page, under: string) {
  const { items } = await ask<{ items: BankAccount[] }>(
    page,
    `/api${under}/bank-accounts`,
  );
  expect(items.map((account) => account.fund.code)).toEqual([
    "operating",
    "reserve",
  ]);
  return items as [BankAccount, BankAccount];
}

/** The rows of a register's table on the page, without its foot, each as
 * the world's files would say it, with the day in words. */
function shownAs(rows: Paid[]): string[][] {
  return rows.map((row) => [
    dayWords(row.day),
    row.paidBy,
    row.number,
    row.paidTo,
    row.invoice,
    row.what,
    tableText(row.cents),
  ]);
}

/** Rows gathered by their first cell, the day, each day's rows sorted, so
 * that the rows of a day are compared as a set. */
function byDay(rows: string[][]): Map<string, string[]> {
  const days = new Map<string, string[]>();
  for (const row of rows) {
    const day = row[0] ?? "";
    days.set(day, [...(days.get(day) ?? []), row.join(" | ")].sort());
  }
  return days;
}

const REGISTER_COLUMNS = [
  "Day",
  "Paid by",
  "Number or reference",
  "Paid to",
  "Invoice",
  "For",
  "Amount",
];

// protects=B1-20: after `make check` the check register of the first association for February 2025 is the money that left its two cash accounts by the world's own files: every payment to a vendor issued from the account, with how it was paid, its number or reference, the vendor's name, the invoice and what it was for, and, from the operating account, the transfer to reserve and the bank's fee; and each account's total is that account's Credits on the Trial balance page of the same month;
// fails_when=an account's count or total differs from the world's files or from 39 and 81,346.41 and 1 and 5,092.41, a payment, the transfer or the fee is missing, a row of a day differs from the files' rows of that day in a cell, a row is listed that the files do not hold, the days do not stand oldest first, a kind of entry is shown as stored, a total differs from the Credits the Trial balance page shows for that cash account, or anything but the sign-in is sent;
// no_claim=Chromium only; the admin; one association and one month, as the world's files are: the 39 are every line of the register, the transfer and the fee among the payments to vendors, and a general entry or a reversal that credits cash is not in this world; the order within a day is the page's and is not held to the files; the Trial balance's figure is read on its page, whose own tests hold it.
test("the check register of February is the world's payments, the transfer and the fee, and totals to the trial balance's credits", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const [operatingBank, reserveBank] = await bankAccounts(page, under);

  await page.goto(`${under}/statements?period=${PERIOD}&view=check-register`);
  await expect(heading(page, "Check register", 2)).toBeVisible();
  await expect(page).toHaveURL(/period=2025-02&view=check-register$/);
  await expectUnderTheHeader(page, "the check register");
  await expect(page.locator(".statement-view .sheet-line")).toHaveText([
    "For February 2025",
    "Amounts in US dollars",
  ]);
  await expect(
    page
      .getByRole("main")
      .getByRole("navigation", { name: "Statement", exact: true })
      .locator('a[aria-current="page"]'),
  ).toHaveText(["Check register"]);
  await expect(page.locator(".period-status")).toHaveText("Closed");

  const totals: Record<string, string> = {};
  for (const [account, bank, count, total] of [
    ["operating", operatingBank, 39, "81,346.41"],
    ["reserve", reserveBank, 1, "5,092.41"],
  ] as const) {
    const said = registerSays(account);
    // The files as they are: 38 payments to vendors, one transfer and one
    // fee.
    expect(said, account).toHaveLength(count);
    expect(
      tableText(said.reduce((sum, row) => sum + row.cents, 0)),
      account,
    ).toBe(total);

    const section = sectionOf(page, bank.account.name);
    await expect(section.locator("p")).toHaveText([
      `${bank.fund.name} · ${bank.name}`,
      count === 1 ? "1 payment" : `${count} payments`,
    ]);
    const table = section.getByRole("table", {
      name: bank.account.name,
      exact: true,
    });
    await expect(table.locator("thead th")).toHaveText(REGISTER_COLUMNS);
    const rows = await rowsOf(table);
    const foot = rows.pop();
    expect(rows, account).toHaveLength(count);
    // The rows of each day, taken as a set, are the files' rows of that
    // day, and the days stand oldest first.
    expect(byDay(rows), account).toEqual(byDay(shownAs(said)));
    expect(
      rows.map((row) => row[0]),
      account,
    ).toEqual(said.map((row) => dayWords(row.day)));
    // The foot: "Total" under Paid by, and the account's total.
    expect(foot, account).toEqual(["", "Total", "", "", "", "", total]);
    // No kind of entry is shown as stored.
    expect(rows.flat().join(" "), account).not.toMatch(
      /vendor_payment|interfund_transfer|bank_item/,
    );
    totals[bank.account.code] = total;
  }
  // The transfer and the fee stand among the operating account's rows.
  const operating = await rowsOf(
    sectionOf(page, operatingBank.account.name).getByRole("table"),
  );
  expect(
    operating.filter((row) => row[1] === "Transfer between funds"),
  ).toEqual([
    [
      "Feb 25, 2025",
      "Transfer between funds",
      "",
      "",
      "",
      "Transfer to reserve",
      "23,596.00",
    ],
  ]);
  expect(operating.filter((row) => row[1] === "Bank fee")).toEqual([
    ["Feb 28, 2025", "Bank fee", "", "", "", "Monthly service fee", "25.00"],
  ]);
  expect(operating[0]).toEqual([
    "Feb 1, 2025",
    "Bank transfer",
    "ACH-000011",
    "Henderson and Sons",
    operating[0]?.[4],
    operating[0]?.[5],
    "1,262.03",
  ]);

  // Each total is the Credits of that cash account on the Trial balance
  // page of the same month.
  await page.goto(`${under}/trial-balance?period=${PERIOD}`);
  await expect(heading(page, "Trial balance")).toBeVisible();
  await expect(page.getByText("In balance", { exact: true })).toBeVisible();
  for (const [code, total] of Object.entries(totals)) {
    const row = page.locator("tr.account").filter({
      has: page.getByRole("cell", { name: code, exact: true }),
    });
    await expect(row).toHaveCount(1);
    // Code, account, opening, debits, credits.
    await expect(row.locator("td").nth(4), code).toHaveText(total);
  }
  expect(Object.keys(totals)).toEqual(["1000", "1500"]);

  expect(made).toEqual(["POST /api/auth/login"]);
});

type TrialAccount = {
  code: string;
  name: string;
  opening_debit_cents: number;
  opening_credit_cents: number;
  debit_cents: number;
  credit_cents: number;
  closing_debit_cents: number;
  closing_credit_cents: number;
};
type TrialBalance = {
  funds: {
    code: string;
    name: string;
    debit_cents: number;
    credit_cents: number;
    accounts: TrialAccount[];
  }[];
};

/** One account of the general ledger as the page draws it. */
type Drawn = {
  heading: string;
  opening: string;
  lines: {
    day: string;
    entry: string;
    by: string;
    debit: string;
    credit: string;
  }[];
  total: [string, string];
  closing: string;
};

/**
 * A fund's table of the general ledger, read as its accounts: each
 * account's heading row, its opening balance, its lines, its total and
 * its closing balance, in the table's order, and the table's foot.
 */
async function ledgerOf(table: Locator) {
  const rows = await rowsOf(table);
  const foot = rows.pop() ?? [];
  const accounts: Drawn[] = [];
  for (const row of rows) {
    const [
      day = "",
      entry = "",
      by = "",
      debit = "",
      credit = "",
      balance = "",
    ] = row;
    const last = accounts.at(-1);
    if (row.length === 1) {
      accounts.push({
        heading: day,
        opening: "",
        lines: [],
        total: ["", ""],
        closing: "",
      });
    } else if (last === undefined) {
      throw new Error(`a row before the first account: ${row.join(" | ")}`);
    } else if (day === "" && entry === "Opening balance") {
      expect([by, debit, credit]).toEqual(["", "", ""]);
      last.opening = balance;
    } else if (day === "" && entry === "Closing balance") {
      expect([by, debit, credit]).toEqual(["", "", ""]);
      last.closing = balance;
    } else if (day === "" && entry === "Total") {
      expect([by, balance]).toEqual(["", ""]);
      last.total = [debit, credit];
    } else {
      // A line: its amount under one side, and no balance.
      expect(balance, row.join(" | ")).toBe("");
      expect(
        [debit, credit].filter((cell) => cell !== ""),
        row.join(" | "),
      ).toHaveLength(1);
      last.lines.push({ day, entry, by, debit, credit });
    }
  }
  return { accounts, foot };
}

// protects=B1-21: after `make check` the general ledger of the first association for February 2025 is the ledger behind its trial balance: every account of the chart under its fund, in the trial balance's order, with the opening balance, the total and the closing balance the trial balance's endpoint gives it; and its lines are the month the world's files tell: the payments received and what left the account under operating cash, the transfer and the interest under reserve cash, the bank's fee, the interest, the assessments and the month's invoices;
// fails_when=an account of the chart is missing, out of order or under the other fund, an opening balance, a total or a closing balance differs from the endpoint's figures or is written without its side, operating cash does not hold as many lines as the payments received and its register's rows together, its debits or its credits differ from the files, reserve cash's debits are not the transfer and the interest or its credits not its register's total, Bank fees holds anything but the one fee, Interest income anything but the one interest, the credits of Assessments or of Reserve assessments differ from the month's assessments, the debits of the operating fund's expense accounts differ from the month's operating invoices and the fee, a fund's foot is not the fund's two totals, a line names nobody who posted it, or anything but the sign-in is sent;
// no_claim=Chromium only; the admin; one association and one month; the trial balance is the endpoint's own answer, which the server's tests and `verify_ledger` hold; the page is some thousands of rows long, and each line is read once.
test("the general ledger of February is the trial balance with the lines the world's files tell", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const balance = await ask<TrialBalance>(
    page,
    `/api${under}/trial-balance?period=${PERIOD}`,
  );
  expect(balance.funds.map((fund) => fund.code)).toEqual([
    "operating",
    "reserve",
  ]);
  expect(balance.funds.flatMap((fund) => fund.accounts)).toHaveLength(26);

  await page.goto(`${under}/statements?period=${PERIOD}&view=general-ledger`);
  await expect(heading(page, "General ledger", 2)).toBeVisible();
  await expect(page).toHaveURL(/period=2025-02&view=general-ledger$/);
  await expectUnderTheHeader(page, "the general ledger");
  await expect(page.locator(".statement-view .sheet-line")).toHaveText([
    "For February 2025",
    "Amounts in US dollars",
  ]);
  await expect(page.locator(".period-status")).toHaveText("Closed");
  // A section for each fund, in the trial balance's order.
  await expect(
    page.getByRole("main").getByRole("heading", { level: 3 }),
  ).toHaveText(balance.funds.map((fund) => fund.name));

  const drawn = new Map<string, Drawn>();
  for (const fund of balance.funds) {
    const table = sectionOf(page, fund.name).getByRole("table", {
      name: fund.name,
      exact: true,
    });
    await expect(table.locator("thead th")).toHaveText([
      "Day",
      "Entry",
      "Posted by",
      "Debit",
      "Credit",
      "Balance",
    ]);
    const { accounts, foot } = await ledgerOf(table);
    // Every account of the fund, in the trial balance's order, with the
    // endpoint's figures.
    expect(
      accounts.map((account) => account.heading),
      fund.name,
    ).toEqual(
      fund.accounts.map((account) => `${account.code} ${account.name}`),
    );
    for (const [at, account] of fund.accounts.entries()) {
      const shown = accounts[at] as Drawn;
      const where = `${account.code} ${account.name}`;
      expect(shown.opening, where).toBe(
        balanceText(account.opening_debit_cents, account.opening_credit_cents),
      );
      expect(shown.total, where).toEqual([
        tableText(account.debit_cents),
        tableText(account.credit_cents),
      ]);
      expect(shown.closing, where).toBe(
        balanceText(account.closing_debit_cents, account.closing_credit_cents),
      );
      // Its lines add up to its total, and each names who posted it.
      expect(
        shown.lines.reduce((sum, line) => sum + centsOf(line.debit), 0),
        where,
      ).toBe(account.debit_cents);
      expect(
        shown.lines.reduce((sum, line) => sum + centsOf(line.credit), 0),
        where,
      ).toBe(account.credit_cents);
      for (const line of shown.lines) {
        expect(line.by, where).not.toBe("");
        expect(line.day, where).toMatch(/^Feb \d{1,2}, 2025$/);
      }
      drawn.set(account.code, shown);
    }
    // The fund's foot: its two totals.
    expect(foot, fund.name).toEqual([
      "",
      "Total",
      "",
      tableText(fund.debit_cents),
      tableText(fund.credit_cents),
      "",
    ]);
  }
  expect(drawn.size).toBe(26);

  // From the world's files, apart from the product.
  const events = worldEvents();
  const received = inTheMonth(events, "payment_received");
  const operating = registerSays("operating");
  const reserve = registerSays("reserve");
  const out = (rows: Paid[]) => rows.reduce((sum, row) => sum + row.cents, 0);
  const transfer = sumOf(inTheMonth(events, "reserve_transfer"));
  const bank = inTheMonth(events, "bank_transaction");
  const fee = sumOf(bank.filter((event) => event.kind === "fee"));
  const interest = sumOf(bank.filter((event) => event.kind === "interest"));
  const due = inTheMonth(events, "assessment_due");
  const shares = due.reduce(
    (sum, event) => sum + (event.reserve_cents ?? 0),
    0,
  );
  const invoices = sumOf(
    inTheMonth(events, "vendor_invoice_received").filter(
      (event) => event.fund === "operating",
    ),
  );
  expect([received.length, operating.length, reserve.length]).toEqual([
    266, 39, 1,
  ]);
  expect([transfer, fee, interest].every((cents) => cents > 0)).toBe(true);
  const account = (code: string) => drawn.get(code) as Drawn;
  const debits = (code: string) =>
    account(code).lines.reduce((sum, line) => sum + centsOf(line.debit), 0);
  const credits = (code: string) =>
    account(code).lines.reduce((sum, line) => sum + centsOf(line.credit), 0);

  // Operating cash: as many lines as the payments received and its
  // register's rows together, 305.
  expect(account("1000").heading).toBe("1000 Operating cash");
  expect(account("1000").lines).toHaveLength(
    received.length + operating.length,
  );
  expect(account("1000").lines).toHaveLength(305);
  expect(debits("1000")).toBe(sumOf(received));
  expect(credits("1000")).toBe(out(operating));
  expect(account("1000").opening).toBe("253,077.34 Dr");
  expect(account("1000").total).toEqual(["92,302.00", "81,346.41"]);
  expect(account("1000").closing).toBe("264,032.93 Dr");
  // Reserve cash: the transfer and the interest in, its register's total
  // out.
  expect(account("1500").heading).toBe("1500 Reserve cash");
  expect(debits("1500")).toBe(transfer + interest);
  expect(credits("1500")).toBe(out(reserve));
  expect(account("1500").opening).toBe("810,565.65 Dr");
  expect(account("1500").total).toEqual(["26,209.70", "5,092.41"]);
  expect(account("1500").closing).toBe("831,682.94 Dr");
  // Bank fees: one debit, the fee. Interest income: one credit.
  const named = (name: string) => {
    const found = [...drawn.values()].filter((one) =>
      one.heading.endsWith(` ${name}`),
    );
    expect(found, name).toHaveLength(1);
    return found[0] as Drawn;
  };
  expect(
    named("Bank fees").lines.map((line) => [line.debit, line.credit]),
  ).toEqual([[tableText(fee), ""]]);
  expect(
    named("Interest income").lines.map((line) => [line.debit, line.credit]),
  ).toEqual([["", tableText(interest)]]);
  // Assessments and Reserve assessments: the month's assessments less
  // their reserve shares, and those shares.
  expect(due).toHaveLength(272);
  expect(named("Assessments").total).toEqual([
    DASH,
    tableText(sumOf(due) - shares),
  ]);
  expect(named("Reserve assessments").total).toEqual([DASH, tableText(shares)]);
  // The operating fund's expense accounts: the month's operating invoices
  // and the fee.
  const expenses = (balance.funds[0]?.accounts ?? []).filter((one) =>
    one.code.startsWith("6"),
  );
  expect(expenses.length).toBeGreaterThan(5);
  expect(expenses.reduce((sum, one) => sum + debits(one.code), 0)).toBe(
    invoices + fee,
  );

  expect(made).toEqual(["POST /api/auth/login"]);
});

/** A file of comma-separated values, written by this file's own writer:
 * fields parted by a comma, a field with a comma, a quote or a line end
 * between double quotes, and each row ended by a carriage return and a
 * line feed. */
function fileOf(rows: string[][]): Buffer {
  const field = (text: string) =>
    /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
  return Buffer.from(
    rows.map((row) => `${row.map(field).join(",")}\r\n`).join(""),
    "utf8",
  );
}

/** The rows of a file of comma-separated values, read back. */
function rowsOfFile(file: Buffer): string[][] {
  const text = file.toString("utf8");
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;
  for (let at = 0; at < text.length; at += 1) {
    const sign = text[at];
    if (quoted) {
      if (sign === '"' && text[at + 1] === '"') {
        field += '"';
        at += 1;
      } else if (sign === '"') {
        quoted = false;
      } else {
        field += sign;
      }
    } else if (sign === '"') {
      quoted = true;
    } else if (sign === ",") {
      row.push(field);
      field = "";
    } else if (sign === "\r" && text[at + 1] === "\n") {
      row.push(field);
      rows.push(row);
      row = [];
      field = "";
      at += 1;
    } else {
      field += sign;
    }
  }
  expect([row, field]).toEqual([[], ""]);
  return rows;
}

/**
 * Presses "Download CSV" and returns the file the browser was handed: its
 * suggested name and its bytes. Every request the page makes while it
 * does, a GET among them, is held to the file's own address, which is no
 * address of the server.
 */
async function download(page: Page) {
  const asked: Request[] = [];
  const listen = (request: Request) => asked.push(request);
  page.on("request", listen);
  const [file] = await Promise.all([
    page.waitForEvent("download"),
    page
      .getByRole("main")
      .getByRole("button", { name: "Download CSV", exact: true })
      .click(),
  ]);
  const path = await file.path();
  page.off("request", listen);
  // Nothing was asked of the server: the one address a press may open is
  // the page's own address of the file.
  expect(
    asked
      .map((request) => request.url())
      .filter((url) => !url.startsWith("blob:")),
  ).toEqual([]);
  return { name: file.suggestedFilename(), bytes: readFileSync(path) };
}

// protects=B1-22: a table is taken away as a file the page makes itself: a press on "Download CSV" on the check register raises one download, named after the association, the report and the month, whose bytes are those of the register's rows by the world's files, with a vendor's name that holds a comma in one field and an amount as a plain number; and the same button on the Trial balance saves that month's trial balance;
// fails_when=a press raises no download, asks the server for anything, a GET among it, suggests another name than the association's name of the world's file, `check-register` and the month, the file's bytes differ from the bytes this file writes from the world's rows in the page's order, it does not hold 42 rows after its header, forty payments and two totals, the rows of a day differ from the world's as a set, "Gonzalez, King and Dodson" does not stand between quotes, its amount is not `1058.74` or the file holds `1,058.74`, or the Trial balance's file is named otherwise or does not hold 26 rows marked `Item`;
// no_claim=Chromium only, which raises a download for the link the page presses: where a person's browser saves a file, whether it asks first and how a sheet opens it are not tried; the order of two rows of one day is the page's, taken from the table it draws.
test("a press on Download CSV saves the check register's file, made in the page", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const banks = await bankAccounts(page, under);

  await page.goto(`${under}/statements?period=${PERIOD}&view=check-register`);
  await expect(heading(page, "Check register", 2)).toBeVisible();
  await expectUnderTheHeader(page, "the check register");

  // The rows this file writes: the world's rows of each account, in the
  // page's order within a day, and the account's total.
  const wanted: string[][] = [
    [
      "Row",
      "Fund",
      "Code",
      "Cash account",
      "Bank account",
      "Day",
      "Paid by",
      "Number or reference",
      "Paid to",
      "Invoice",
      "For",
      "Amount",
    ],
  ];
  for (const bank of banks) {
    const said = registerSays(bank.fund.code as "operating" | "reserve");
    const table = sectionOf(page, bank.account.name).getByRole("table", {
      name: bank.account.name,
      exact: true,
    });
    await expect(table).toBeVisible();
    const shown = (await rowsOf(table)).slice(0, -1);
    expect(byDay(shown), bank.name).toEqual(byDay(shownAs(said)));
    // The page's order: each row of the page is the world's row of that
    // day with the same number, vendor and amount.
    const place = [
      bank.fund.name,
      bank.account.code,
      bank.account.name,
      bank.name,
    ];
    for (const row of shown) {
      const found = said.filter(
        (one) => shownAs([one])[0]?.join(" | ") === row.join(" | "),
      );
      expect(found, row.join(" | ")).toHaveLength(1);
      const one = found[0] as Paid;
      wanted.push([
        "Item",
        ...place,
        one.day,
        one.paidBy,
        one.number,
        one.paidTo,
        one.invoice,
        one.what,
        plainText(one.cents),
      ]);
    }
    wanted.push([
      "Total",
      ...place,
      "",
      "Total",
      "",
      "",
      "",
      "",
      plainText(said.reduce((sum, row) => sum + row.cents, 0)),
    ]);
  }
  // Forty payments and two totals, after the header.
  expect(wanted).toHaveLength(1 + 42);

  const saved = await download(page);
  const kept = associationName()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
  expect(saved.name).toBe(`${kept}-check-register-${PERIOD}.csv`);
  expect(saved.name).toBe(
    "taylor-homeowners-association-check-register-2025-02.csv",
  );
  // Byte for byte what this file writes.
  expect(saved.bytes.equals(fileOf(wanted))).toBe(true);
  const rows = rowsOfFile(saved.bytes);
  expect(rows).toEqual(wanted);
  expect(rows.filter((row) => row[0] === "Item")).toHaveLength(40);
  expect(rows.filter((row) => row[0] === "Total")).toHaveLength(2);
  // No mark before the header, and a carriage return and a line feed at
  // the end.
  expect(saved.bytes[0]).toBe("R".charCodeAt(0));
  expect([...saved.bytes.subarray(-2)]).toEqual([13, 10]);
  // A name with a comma is one field between quotes, and its amount a
  // plain number.
  const text = saved.bytes.toString("utf8");
  expect(text).toContain(',"Gonzalez, King and Dodson",');
  expect(text).toContain(",1058.74\r\n");
  expect(text).not.toContain("1,058.74");
  const gonzalez = rows.filter((row) => row[8] === "Gonzalez, King and Dodson");
  expect(gonzalez.map((row) => [row[5], row[6], row[7], row[11]])).toEqual([
    ["2025-02-10", "Check", "1017", "1058.74"],
  ]);
  // The table on the page is as it was, and nothing more was asked.
  await expect(heading(page, "Check register", 2)).toBeVisible();
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);

  // The same button on the Trial balance.
  await page.goto(`${under}/trial-balance?period=${PERIOD}`);
  await expect(heading(page, "Trial balance")).toBeVisible();
  await expect(page.getByText("In balance", { exact: true })).toBeVisible();
  const trial = await download(page);
  expect(trial.name).toBe(`${kept}-trial-balance-${PERIOD}.csv`);
  const lines = rowsOfFile(trial.bytes);
  expect(lines[0]).toEqual([
    "Row",
    "Fund",
    "Group",
    "Code",
    "Account",
    "Opening debit",
    "Opening credit",
    "Debits",
    "Credits",
    "Closing debit",
    "Closing credit",
  ]);
  expect(lines.filter((row) => row[0] === "Item")).toHaveLength(26);
  expect(lines.find((row) => row[3] === "1000")?.slice(4)).toEqual([
    "Operating cash",
    "253077.34",
    "0.00",
    "92302.00",
    "81346.41",
    "264032.93",
    "0.00",
  ]);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=B1-23 and B1-27: after `make check` the Board packets page of the first association says, for February 2025, what boards commonly review, where each thing is in the product and whether the month's latest packet, version 3, holds it; each link opens its page on February 2025; the field shows another closed month's packet; and the packet form's field is still the one thing the label "Month" finds;
// fails_when=the line does not name February 2025, version 3, or leads to another packet than the first row of the table of packets, a row or an answer differs, five rows do not read "In the packet", the check register does not read "In part", the bank's statements or the general ledger do not read "Not in the packet", a link opens a page that shows another month, another account or another heading, January 2025 does not show version 1, the label "Month" finds something in `main` while the form is shut or more than the form's field once it is open, or anything but the sign-in is sent;
// no_claim=Chromium only; the admin; the packets the earlier browser files left: three of February and one of January; what a packet holds is read from its content, which the page's own tests hold.
test("the list of what boards commonly review says what February's latest packet holds, and its links lead there", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const [operatingBank, reserveBank] = await bankAccounts(page, under);
  const main = page.getByRole("main");
  const list = main.getByRole("region", { name: LIST, exact: true });
  const table = main.getByRole("table", { name: LIST, exact: true });
  const line = list.locator(".board-list-packet");

  await page.goto(`${under}/board-packets`);
  await expect(heading(page, "Board packets")).toBeVisible();
  await expectUnderTheHeader(page, "the board packets");
  await expect(table).toBeVisible();
  // Last on the page, under the table of packets.
  expect(
    await list.evaluate(
      (section) => section.parentElement?.lastElementChild === section,
    ),
  ).toBe(true);
  await expect(main.getByRole("heading", { level: 2 })).toHaveText([LIST]);
  await expect(list.getByLabel("List for")).toHaveValue(PERIOD);
  await expect(line).toHaveText("Latest packet: February 2025, version 3");
  const packets = main.getByRole("table", {
    name: "Board packets",
    exact: true,
  });
  const first = packets.locator("tbody tr").first();
  await expect(first.locator("td").nth(1)).toHaveText("3");
  expect(await line.getByRole("link").getAttribute("href")).toBe(
    await first.getByRole("link").getAttribute("href"),
  );

  // The eight rows, with their answers.
  const statementsBank =
    "Not held as a document. The lines of each statement, as they were taken in, stand under its reconciliation on the Bank page.";
  await expect(table.locator("thead th")).toHaveText([
    "A board commonly reviews",
    "In the product",
    "In the packet",
  ]);
  expect(
    await table.evaluate((element) =>
      Array.from(element.querySelectorAll("tbody tr"), (row) =>
        Array.from(row.children, (cell) => cell.textContent ?? ""),
      ),
    ),
  ).toEqual([
    [
      "Reconciliation of the operating account",
      `Bank reconciliation: ${operatingBank.name}`,
      "In the packet",
    ],
    [
      "Reconciliation of the reserve account",
      `Bank reconciliation: ${reserveBank.name}`,
      "In the packet",
    ],
    [
      "Actual income and expenses against the budget",
      "Income statement",
      "In the packet",
    ],
    ["The bank's statements", statementsBank, "Not in the packet"],
    ["Income and expense statement", "Income statement", "In the packet"],
    [
      "Check register",
      "Check register",
      "In part The packet lists the payments made to vendors. It does not list a bank's fee or a transfer between the funds.",
    ],
    ["General ledger", "General ledger", "Not in the packet"],
    ["Owners who are behind", "Owners' balances by age", "In the packet"],
  ]);

  // Each link leads to a page that shows February 2025 in its month's
  // field and its own heading.
  const links: [number, string, string, string | null][] = [
    [0, "Reconciliation", "bank", operatingBank.id],
    [1, "Reconciliation", "bank", reserveBank.id],
    [2, "Income statement", "statements", null],
    [3, "Income statement", "statements", null],
    [4, "Check register", "statements", null],
    [5, "General ledger", "statements", null],
    [6, "Owners' balances by age", "statements", null],
  ];
  await expect(table.getByRole("link")).toHaveCount(links.length);
  for (const [at, title, place, account] of links) {
    await page.goto(`${under}/board-packets`);
    await expect(table).toBeVisible();
    const words = (await table.getByRole("link").nth(at).textContent()) ?? "";
    await table.getByRole("link").nth(at).click();
    await expect(page, words).toHaveURL(new RegExp(`${under}/${place}\\?`));
    await expect(page, words).toHaveURL(/period=2025-02/);
    await expect(heading(page, title, 2), words).toBeVisible();
    await expect(main.getByLabel("Month"), words).toHaveValue(PERIOD);
    if (account !== null) {
      // The reconciliation of that fund's own account.
      await expect(main.getByLabel("Account"), words).toHaveValue(account);
    }
  }

  // The field: January 2025, whose one packet is version 1.
  await page.goto(`${under}/board-packets`);
  await expect(table).toBeVisible();
  await list.getByLabel("List for").selectOption("2025-01");
  await expect(line).toHaveText("Latest packet: January 2025, version 1");
  await expect(page).toHaveURL(/board-packets\?period=2025-01$/);
  await expect(table.getByRole("link").first()).toHaveAttribute(
    "href",
    new RegExp(`account=${operatingBank.id}&period=2025-01$`),
  );

  // With the list drawn, the label "Month" finds nothing in `main` while
  // the form is shut, and the form's field alone once the button is
  // pressed. Nothing is sent: the form is cancelled.
  await expect(main.getByLabel("Month")).toHaveCount(0);
  await main
    .getByRole("button", { name: "Make a packet", exact: true })
    .click();
  await expect(main.getByLabel("Month")).toHaveCount(1);
  expect(
    await main
      .getByLabel("Month")
      .evaluate((field) => field.closest("form")?.className),
  ).toBe("packet-form");
  await expect(main.getByRole("heading", { level: 2 })).toHaveText([
    "Make a packet",
    LIST,
  ]);
  await main.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(main.getByLabel("Month")).toHaveCount(0);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=B1-24 and look rule 7: a printed check register and a printed general ledger are what a printed statement is: the association's name, the report's heading with its lines, and its tables, and nothing that is of the screen alone; and the row of the button "Download CSV" is printed on no page, the Trial balance among them;
// fails_when=under print media, on one of the two tabs, the header's name, the report's heading, a line under it or a table is hidden, the side navigation, the association's tabs, the page's title, the tabs of the statements, the row of the month or the button is shown, a link is visible in `main`, a fund's section still scrolls or keeps its border, a table's heading rows are not a header group, its foot is left a footer group or a row may be cut in two; or the row of the button is displayed on the Statements page or on the Trial balance, or the Trial balance loses its title, its month or its accounts' names;
// no_claim=Chromium only; print is read in what a browser computes under print media, not on paper.
test("on paper the two reports are their heading, their lines and their tables, and the button's row is printed on no page", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const main = page.getByRole("main");
  const header = page.getByRole("region", {
    name: "Association in view",
    exact: true,
  });
  const tools = main.locator("div.table-tools");
  const displayOf = (part: Locator) =>
    part.evaluate((element) => getComputedStyle(element).display);

  for (const [view, title, sections] of [
    ["check-register", "Check register", ["Operating cash", "Reserve cash"]],
    ["general-ledger", "General ledger", ["Operating fund", "Reserve fund"]],
  ] as const) {
    await page.emulateMedia({ media: "screen" });
    await page.goto(`${under}/statements?period=${PERIOD}&view=${view}`);
    await expect(heading(page, title, 2)).toBeVisible();
    await expectUnderTheHeader(page, title);
    for (const name of sections) {
      await expect(
        sectionOf(page, name).getByRole("table", { name, exact: true }),
      ).toBeVisible();
    }
    // What is of the screen alone, found while it is shown.
    const ofTheScreen = [
      page.locator("header.app-header"),
      page.locator('nav[aria-label="Association"]'),
      main.locator("h1"),
      main.locator('nav[aria-label="Statement"]'),
      main.locator("a.month-link").first(),
      main.locator("a.month-link").last(),
      main.locator("select.month-select"),
      main.locator(".period-status"),
      tools,
      main.getByRole("button", { name: "Download CSV", exact: true }),
      header.getByRole("link", { name: "Change association", exact: true }),
    ];
    for (const part of ofTheScreen) {
      await expect(part, title).toBeVisible();
    }
    expect(await displayOf(tools), title).toBe("flex");

    // On paper.
    await page.emulateMedia({ media: "print" });
    await expectUnderTheHeader(page, `${title} on paper`);
    await expect(heading(page, title, 2), title).toBeVisible();
    const lines = page.locator(".statement-view .sheet-line");
    await expect(lines).toHaveText([
      "For February 2025",
      "Amounts in US dollars",
    ]);
    for (let at = 0; at < 2; at += 1) {
      await expect(lines.nth(at), title).toBeVisible();
    }
    for (const part of ofTheScreen) {
      await expect(part, title).toBeHidden();
    }
    expect(await displayOf(tools), title).toBe("none");
    await expect(main.getByRole("link"), title).toHaveCount(0);
    for (const name of sections) {
      const section = sectionOf(page, name);
      const sheet = section.getByRole("table", { name, exact: true });
      await expect(sheet, name).toBeVisible();
      await expect(sheet.locator("tfoot tr"), name).toBeVisible();
      // The section is no card and does not scroll; the table's heading
      // rows are a header group and its foot a group of rows; and no row
      // is cut in two.
      expect(
        await section.evaluate((element) => {
          const style = getComputedStyle(element);
          return [style.overflowX, style.boxShadow, style.borderTopWidth];
        }),
        name,
      ).toEqual(["visible", "none", "0px"]);
      expect(
        await sheet.evaluate((element) => ({
          head: getComputedStyle(element.querySelector("thead") as Element)
            .display,
          foot: getComputedStyle(element.querySelector("tfoot") as Element)
            .display,
          rows: [
            ...new Set(
              Array.from(
                element.querySelectorAll("tr"),
                (row) => getComputedStyle(row).breakInside,
              ),
            ),
          ],
        })),
        name,
      ).toEqual({
        head: "table-header-group",
        foot: "table-row-group",
        rows: ["avoid"],
      });
    }
    // Nothing scrolls sideways: the document is no wider than the window.
    expect(
      await page.evaluate(
        () =>
          document.documentElement.scrollWidth <=
          document.documentElement.clientWidth,
      ),
      title,
    ).toBe(true);
  }

  // The Trial balance prints no such row either, and is otherwise what it
  // is: its title, its month and its accounts' names.
  await page.emulateMedia({ media: "screen" });
  await page.goto(`${under}/trial-balance?period=${PERIOD}`);
  await expect(heading(page, "Trial balance")).toBeVisible();
  await expect(page.getByText("In balance", { exact: true })).toBeVisible();
  await expect(tools).toBeVisible();
  expect(await displayOf(tools)).toBe("flex");
  await page.emulateMedia({ media: "print" });
  expect(await displayOf(tools)).toBe("none");
  await expect(tools).toBeHidden();
  await expect(
    main.getByRole("button", { name: "Download CSV", exact: true }),
  ).toBeHidden();
  await expect(heading(page, "Trial balance")).toBeVisible();
  await expect(main.locator("select.month-select")).toBeVisible();
  await expect(main.locator("select.month-select")).toHaveValue(PERIOD);
  await expect(main.locator(".period-status")).toBeVisible();
  for (const name of ["Operating cash", "Reserve cash", "Assessments"]) {
    await expect(main.getByText(name, { exact: true }), name).toBeVisible();
  }
  await page.emulateMedia({ media: "screen" });

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=B1-25 and the look's rule for small windows: a person can read the two reports and the list on a telephone: at 390 by 844 the document is no wider than the window on both new tabs and on the Board packets page with its list, a report's table scrolls inside its fund's section and the list's table inside its card, never the page, and each of the six tabs of the statements is wholly in the window;
// fails_when=at 390 by 844 the document is wider than the window on one of the two tabs or on the Board packets page, a report's table is no wider than its section or the section does not scroll, the list's table does not stand in a card or is wider than a card that does not scroll, the tabs of the statements scroll or are not six, or a tab is cut off by the window's edge;
// no_claim=Chromium only; one size of window; the admin.
test("at 390 by 844 the two reports and the list fit the window, and their tables scroll inside", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const main = page.getByRole("main");
  const tabs = main.getByRole("navigation", { name: "Statement", exact: true });

  for (const [view, title, name] of [
    ["check-register", "Check register", "Operating cash"],
    ["general-ledger", "General ledger", "Operating fund"],
  ] as const) {
    await page.goto(`${under}/statements?period=${PERIOD}&view=${view}`);
    await expect(heading(page, title, 2)).toBeVisible();
    const section = sectionOf(page, name);
    const sheet = section.getByRole("table", { name, exact: true });
    await expect(sheet).toBeVisible();
    await expectUnderTheHeader(page, title);
    await expectNoSidewaysScroll(page, title);
    // The table is wider than its fund's section, and the section
    // scrolls.
    expect(
      await section.evaluate((element) => ({
        overflow: getComputedStyle(element).overflowX,
        scrolls: element.scrollWidth > element.clientWidth,
        wider:
          (element.querySelector("table") as HTMLElement).offsetWidth >
          element.clientWidth,
      })),
      title,
    ).toEqual({ overflow: "auto", scrolls: true, wider: true });
    // The six tabs wrap and do not scroll, and each is wholly in the
    // window.
    expect(
      await tabs.evaluate((nav) => ({
        overflow: getComputedStyle(nav).overflowX,
        scrolls: nav.scrollWidth > nav.clientWidth,
        wraps: getComputedStyle(nav).flexWrap,
      })),
      title,
    ).toEqual({ overflow: "visible", scrolls: false, wraps: "wrap" });
    await expect(tabs.getByRole("link")).toHaveText([
      "Balance sheet",
      "Income statement",
      "Owners' balances by age",
      "Vendors' bills by age",
      "Check register",
      "General ledger",
    ]);
    for (const box of await tabs.getByRole("link").evaluateAll((links) =>
      links.map((link) => {
        const rect = link.getBoundingClientRect();
        return { left: rect.left, right: rect.right, words: link.textContent };
      }),
    )) {
      expect(box.left, `${title}: ${box.words}`).toBeGreaterThanOrEqual(0);
      expect(box.right, `${title}: ${box.words}`).toBeLessThanOrEqual(
        SMALL.width,
      );
    }
    // The button is in the window as well.
    await expect(
      main.getByRole("button", { name: "Download CSV", exact: true }),
    ).toBeVisible();
  }

  // The Board packets page with its list.
  await page.goto(`${under}/board-packets`);
  await expect(heading(page, "Board packets")).toBeVisible();
  const table = main.getByRole("table", { name: LIST, exact: true });
  await expect(table).toBeVisible();
  await expectUnderTheHeader(page, "the board packets");
  await expectNoSidewaysScroll(page, "the board packets");
  // The list's table stands in its card, and where it is wider than the
  // card the card scrolls.
  const card = table.locator("xpath=..");
  await expect(card).toHaveClass("table-card");
  const fit = await card.evaluate((element) => ({
    overflow: getComputedStyle(element).overflowX,
    scrolls: element.scrollWidth > element.clientWidth,
    wider:
      (element.querySelector("table") as HTMLElement).offsetWidth >
      element.clientWidth,
  }));
  expect(fit.overflow).toBe("auto");
  expect(fit.scrolls).toBe(fit.wider);
  // At this width it is wider: its cells keep room for their words.
  expect(fit.wider).toBe(true);
  // The field and the line about the packet are in the window's width.
  for (const part of [
    main.getByLabel("List for"),
    main.locator(".board-list-packet"),
  ]) {
    const box = await part.boundingBox();
    expect(box?.x ?? -1).toBeGreaterThanOrEqual(0);
    expect((box?.x ?? 0) + (box?.width ?? SMALL.width + 1)).toBeLessThanOrEqual(
      SMALL.width,
    );
  }

  expect(made).toEqual(["POST /api/auth/login"]);
});

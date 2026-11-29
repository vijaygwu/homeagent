import { readFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";

// The Bank reconciliation page and the Statements page in the world as
// `make check` leaves it (docs/specs/u6-money-pages.md, U6-19 and U6-22 to
// U6-24). The file runs after those that change the world, as the admin,
// reads `assoc-001` alone and issues no command.
//
// What the two pages should hold is taken from two places apart from the
// pages: the files the world was replayed from, which the `e2e` service
// sees at /repo, for what the bank says; and the two endpoints themselves,
// asked here with the admin's session, for what the books say. What the
// pages work out, the adjusted bank balance, the totals of a statement and
// the totals across the funds, is worked out here a second time.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
const PERIOD = "2025-02";
const LAST_DAY = "2025-02-28";
const WIDE = { width: 1440, height: 960 };
const SMALL = { width: 390, height: 844 };
const DASH = "\u2013";

type BankEvent = {
  type: string;
  date: string;
  association: string;
  account: string;
  period?: string;
  direction?: "in" | "out";
  amount_cents?: number;
  opening_balance_cents?: number;
  closing_balance_cents?: number;
  line_count?: number;
};

type Item = { entry_date: string; memo: string; amount_cents: number };
type Reconciliation = {
  statement: {
    opening_balance_cents: number;
    closing_balance_cents: number;
    lines: { matched: boolean }[];
  };
  ledger_balance_cents: number;
  deposits_in_transit: { total_cents: number; items: Item[] };
  outstanding_payments: { total_cents: number; items: Item[] };
  difference_cents: number;
  reconciliation: { reconciled_at: string; current: boolean } | null;
};

type Account = { code: string; name: string; amount_cents: number };
type Fund = {
  code: string;
  name: string;
  assets: Account[];
  total_assets_cents: number;
  liabilities: Account[];
  total_liabilities_cents: number;
  fund_balance: {
    accounts: Account[];
    prior_years_net_cents: number;
    net_income_ytd_cents: number;
    end_cents: number;
  };
  total_liabilities_and_fund_balance_cents: number;
};

type IncomeFigures = {
  month_actual_cents: number;
  month_budget_cents: number;
  ytd_actual_cents: number;
  ytd_budget_cents: number;
  annual_budget_cents: number;
};
type IncomeFund = {
  name: string;
  revenue_accounts: (IncomeFigures & { name: string })[];
  expense_accounts: (IncomeFigures & { name: string })[];
  revenue: IncomeFigures;
  expenses: IncomeFigures;
  net: IncomeFigures;
};

/**
 * What the bank says of one account of the association for the month, from
 * the world's own events: the statement's two balances and its count of
 * lines, and the sums of its lines that came in and that went out. Dates
 * are written YYYY-MM-DD, so a day of the month begins with the month.
 */
function bankSays(account: "operating" | "reserve") {
  const events: BankEvent[] = readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8")
    .split("\n")
    // An event of the association has its key in the line.
    .filter((line) => line.includes(`"${ASSOCIATION_KEY}"`))
    .map((line) => JSON.parse(line))
    .filter(
      (event: BankEvent) =>
        event.association === ASSOCIATION_KEY && event.account === account,
    );
  const statements = events.filter(
    (event) => event.type === "bank_statement" && event.period === PERIOD,
  );
  expect(statements, `one statement of ${account} for ${PERIOD}`).toHaveLength(
    1,
  );
  const lines = events.filter(
    (event) =>
      event.type === "bank_transaction" && event.date.startsWith(`${PERIOD}-`),
  );
  const sum = (direction: "in" | "out") =>
    lines
      .filter((line) => line.direction === direction)
      .reduce((total, line) => total + (line.amount_cents ?? 0), 0);
  return {
    openingCents: statements[0]?.opening_balance_cents ?? Number.NaN,
    closingCents: statements[0]?.closing_balance_cents ?? Number.NaN,
    lineCount: statements[0]?.line_count ?? Number.NaN,
    lines: lines.length,
    inCents: sum("in"),
    outCents: sum("out"),
  };
}

/**
 * Whole cents as the sum and a sentence write them: "1,234.56", "0.00" for
 * zero, and a negative in parentheses. The digits are set from the
 * integer's own decimal form.
 */
function figureText(cents: number): string {
  const digits = String(Math.abs(cents)).padStart(3, "0");
  const whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const text = `${whole}.${digits.slice(-2)}`;
  return cents < 0 ? `(${text})` : text;
}

/** Whole cents as a table writes them: a zero is a dash. */
function tableText(cents: number): string {
  return cents === 0 ? DASH : figureText(cents);
}

/** Whole cents from a figure as the two pages write it. */
function centsOf(text: string): number {
  if (text === DASH) {
    return 0;
  }
  expect(text).toMatch(/^\(?\d{1,3}(,\d{3})*\.\d{2}\)?$/);
  expect(text.startsWith("(")).toBe(text.endsWith(")"));
  const cents = Number(text.replace(/[(),.]/g, ""));
  return text.startsWith("(") ? -cents : cents;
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

/** The whole days from a day to the month's last day. */
function daysTo(day: string, last: string): number {
  const at = (text: string) => {
    const [year = 0, month = 0, date = 0] = text.split("-").map(Number);
    return Date.UTC(year, month - 1, date);
  };
  return Math.round((at(last) - at(day)) / 86_400_000);
}

function heading(page: Page, name: string, level = 1): Locator {
  return page.getByRole("heading", { name, exact: true, level });
}

/** The card of the Bank page that a heading of level 3 heads. */
function cardOf(page: Page, name: string): Locator {
  return page.locator(".table-card").filter({ has: heading(page, name, 3) });
}

/** The tabs of the four statements: the `nav` named "Statement" in `main`. */
function statementTabs(page: Page): Locator {
  return page
    .getByRole("main")
    .getByRole("navigation", { name: "Statement", exact: true });
}

/** What the admin's session is answered at an address of the API. */
async function ask<Answer>(page: Page, address: string): Promise<Answer> {
  const response = await page.request.get(address);
  expect(response.status(), address).toBe(200);
  return response.json();
}

type Border = { width: number; style: string; colour: string };
type Cell = { text: string; number: boolean; top: Border; bottom: Border };

/**
 * Every row of a table's body and foot, each cell with its text and the
 * top and the bottom border a browser computes for it. A table here
 * collapses its borders, and a browser computes each cell's own.
 */
function cellsOf(table: Locator): Promise<Cell[][]> {
  return table.evaluate((element) =>
    Array.from(element.querySelectorAll("tbody tr, tfoot tr")).map((row) =>
      Array.from(row.children).map((cell) => {
        const style = getComputedStyle(cell);
        return {
          text: cell.textContent ?? "",
          number: cell.classList.contains("number"),
          top: {
            width: Number.parseFloat(style.borderTopWidth),
            style: style.borderTopStyle,
            colour: style.borderTopColor,
          },
          bottom: {
            width: Number.parseFloat(style.borderBottomWidth),
            style: style.borderBottomStyle,
            colour: style.borderBottomColor,
          },
        };
      }),
    ),
  );
}

/** The colour of the page's title, which is `--ink`. */
function inkOf(page: Page): Promise<string> {
  return page
    .getByRole("main")
    .locator("h1")
    .evaluate((title) => getComputedStyle(title).color);
}

/** A border that is drawn: it has a width and a style. */
function drawn(border: Border): boolean {
  return border.width > 0 && border.style !== "none";
}

/** The single rule: a solid top border in the ink. */
function singleRule(cell: Cell, ink: string): boolean {
  return (
    drawn(cell.top) && cell.top.style === "solid" && cell.top.colour === ink
  );
}

/** The double rule: a double bottom border in the ink. */
function doubleRule(cell: Cell, ink: string): boolean {
  return (
    drawn(cell.bottom) &&
    cell.bottom.style === "double" &&
    cell.bottom.colour === ink
  );
}

/** Whether a cell has a border in the ink, or a double border, at all. */
function ruled(cell: Cell, ink: string): boolean {
  return [cell.top, cell.bottom].some(
    (border) =>
      drawn(border) && (border.colour === ink || border.style === "double"),
  );
}

/**
 * Holds the rules of a table to the rows that should have them: `single`
 * names the rows with a single rule above their figures and `double` those
 * with a double rule under them as well. Every figure of such a row has
 * its rule, wider than the bottom border of the figure's cell above it,
 * and the double rule at least 3px wide; no other figure's cell has
 * either; and no row's first cell has a border in the ink or a double one.
 */
function expectRules(
  rows: Cell[][],
  ink: string,
  { single, double }: { single: string[]; double: string[] },
  where: string,
) {
  const found = { single: [] as string[], double: [] as string[] };
  rows.forEach((row, at) => {
    const [label, ...cells] = row;
    const name = label?.text ?? "";
    if (label && cells.length > 0) {
      // The row's label carries no rule.
      expect(ruled(label, ink), `${where}: the label of ${name}`).toBe(false);
    }
    const figures = cells.filter((cell) => cell.number && cell.text !== "");
    const hasSingle = single.includes(name) || double.includes(name);
    const hasDouble = double.includes(name);
    for (const cell of figures) {
      const which = `${where}: ${name} ${cell.text}`;
      expect(singleRule(cell, ink), `${which}, single`).toBe(hasSingle);
      expect(doubleRule(cell, ink), `${which}, double`).toBe(hasDouble);
      if (hasSingle) {
        // Wider than the bottom border of the cell above it, so that it
        // is the one drawn where the two meet.
        const above = rows[at - 1]?.[row.indexOf(cell)];
        expect(above, `${which}, the cell above`).toBeTruthy();
        expect(cell.top.width, `${which}, wider than above`).toBeGreaterThan(
          above?.bottom.width ?? Number.POSITIVE_INFINITY,
        );
        expect(cell.top.width, which).toBeGreaterThanOrEqual(2);
      }
      if (hasDouble) {
        expect(cell.bottom.width, which).toBeGreaterThanOrEqual(3);
      }
    }
    // A cell of the row that holds no figure carries no rule either.
    for (const cell of cells.filter((other) => !figures.includes(other))) {
      expect(ruled(cell, ink), `${where}: an empty cell of ${name}`).toBe(
        false,
      );
    }
    if (figures.length > 0 && hasSingle) {
      found[hasDouble ? "double" : "single"].push(name);
    }
  });
  // Every row that should have a rule was there, with a figure.
  expect(found, where).toEqual({ single, double });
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

// protects=U6-19: after `make check` the reconciliation of each bank account of the first association for February 2025 is a sum of the world's own figures: the bank's closing balance from the world's file, the four figures the endpoint sends, the adjusted bank balance their sum, and a difference of nothing; the statement's lines are counted and totalled as the world's file gives them and proved to add up; each list counts its items and says how long each has waited; and the single and the double rule are drawn where a browser computes them, over the figures alone; and since the join with the one set of words, the month's state and the reconciliation's are green pills of the one table, and the day it was reconciled is the UTC day of the time the server holds, in words;
// fails_when=a figure of the sum differs from the world's file or the endpoint, the adjusted bank balance is not the closing balance plus the deposits in transit less the outstanding payments, the rows do not come to the difference shown, a count or a total of the statement differs from the world's file, the money in and the money out are exchanged, the proof is an alert or holds another balance, a list's count or an item's days differ from the endpoint's items, a rule is missing, too narrow to be drawn over the border above it, drawn across a row's label or under another row, the pill of a closed month or of a reconciliation that stands has another class, the day beside "Reconciled" is as stored or another day than the UTC day of the server's time, or anything but the sign-in is sent;
// no_claim=Chromium only; the admin; one association and one month; the books' side is the endpoint's own answer, which the server's tests and `verify_ledger` hold; that a rule shows is read in the widths and the styles a browser computes, and seen in the photographs.
test("the reconciliation of both accounts is a sum of the world's figures, with its rules over the figures", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const { items: accounts } = await ask<{
    items: { id: string; name: string; fund: { code: string } }[];
  }>(page, `/api${under}/bank-accounts`);
  expect(accounts.map((account) => account.fund.code)).toEqual([
    "operating",
    "reserve",
  ]);

  for (const account of accounts) {
    const where = account.name;
    const bank = bankSays(account.fund.code as "operating" | "reserve");
    expect(bank.lines, where).toBe(bank.lineCount);
    const answer = await ask<Reconciliation>(
      page,
      `/api/bank-accounts/${account.id}/reconciliation?period=${PERIOD}`,
    );
    await page.goto(`${under}/bank?account=${account.id}&period=${PERIOD}`);
    await expect(heading(page, "Bank reconciliation")).toBeVisible();
    await expectUnderTheHeader(page, where);
    await expect(
      page.getByLabel("Account").locator("option:checked"),
    ).toHaveText(account.name);
    const ink = await inkOf(page);

    // The sum: its six rows, under its heading and its two lines.
    await expect(heading(page, "Reconciliation", 2)).toBeVisible();
    await expect(page.locator(".sum-card .sheet-line")).toHaveText([
      "As of February 28, 2025",
      "Amounts in US dollars",
    ]);
    const sum = page.getByRole("table", {
      name: "Reconciliation",
      exact: true,
    });
    await expect(sum.locator("tr td:first-child")).toHaveText([
      "Statement closing balance",
      "Plus deposits in transit",
      "Less outstanding payments",
      "Adjusted bank balance",
      "Balance in the books",
      "Difference",
    ]);
    const figures = sum.locator("tr td.number");
    // The closing balance is the world's, and each of the five figures
    // that are sent is the endpoint's.
    await expect(figures.nth(0), where).toHaveText(
      figureText(bank.closingCents),
    );
    await expect(figures.nth(0), where).toHaveText(
      figureText(answer.statement.closing_balance_cents),
    );
    await expect(figures.nth(1), where).toHaveText(
      figureText(answer.deposits_in_transit.total_cents),
    );
    await expect(figures.nth(2), where).toHaveText(
      figureText(answer.outstanding_payments.total_cents),
    );
    await expect(figures.nth(4), where).toHaveText(
      figureText(answer.ledger_balance_cents),
    );
    await expect(figures.nth(5), where).toHaveText(
      figureText(answer.difference_cents),
    );
    // The adjusted bank balance, read back to cents, is the first plus the
    // second less the third; and less the balance in the books it is the
    // difference shown, which is nothing.
    const shown = (await figures.allTextContents()).map(centsOf);
    expect(shown, where).toHaveLength(6);
    const [closing = 0, deposits = 0, payments = 0, adjusted = 0, books = 0] =
      shown;
    expect(adjusted, where).toBe(closing + deposits - payments);
    expect(adjusted - books, where).toBe(shown[5]);
    await expect(figures.nth(5), where).toHaveText("0.00");
    await expect(
      page.locator(".sum-card").getByText("In balance", { exact: true }),
    ).toBeVisible();
    await expect(
      page.locator(".sum-card").getByText("Reconciled", { exact: true }),
    ).toBeVisible();
    // The two states are pills of the one table of states
    // (docs/specs/u3-one-set-of-words.md): a reconciliation that stands
    // and a closed month are green. And the day it was reconciled is the
    // UTC day of the time the server holds, in words. That it does not move
    // with a reader's zone is held by `web/src/words.test.tsx`, with a time
    // chosen for it: this run has one zone and the world's time is the gate's.
    await expect(
      page.locator(".sum-card .reconciliation-state .pill"),
      where,
    ).toHaveClass("pill green");
    await expect(page.locator(".period-status"), where).toHaveText("Closed");
    await expect(page.locator(".period-status"), where).toHaveClass(
      "period-status pill green",
    );
    const reconciledAt = answer.reconciliation?.reconciled_at ?? "";
    const [year = "", month = "", day = ""] = reconciledAt
      .slice(0, 10)
      .split("-");
    expect(Number(month), where).toBeGreaterThan(0);
    await expect(page.locator(".sum-card .reconciled-on"), where).toHaveText(
      `on ${MONTH_NAMES[Number(month) - 1]} ${Number(day)}, ${year}`,
    );

    // The statement: its lines counted as the world's file counts them,
    // and its two totals the sums of the month's lines by their direction.
    const unmatched = answer.statement.lines.filter((line) => !line.matched);
    await expect(page.locator(".line-counts dt")).toHaveText([
      "Lines of the statement",
      "Matched",
      "Not matched",
    ]);
    await expect(page.locator(".line-counts dd"), where).toHaveText([
      String(bank.lineCount),
      String(bank.lineCount - unmatched.length),
      String(unmatched.length),
    ]);
    const statement = page.getByRole("table", { name: "Statement" });
    await expect(statement.locator("tbody tr"), where).toHaveCount(
      bank.lineCount,
    );
    await expect(statement.locator("tfoot td.number"), where).toHaveText([
      tableText(bank.inCents),
      tableText(bank.outCents),
    ]);
    // The proof: the world's opening balance, those two sums and the
    // closing balance, and no alert.
    expect(bank.openingCents + bank.inCents - bank.outCents, where).toBe(
      bank.closingCents,
    );
    await expect(page.locator(".proof"), where).toHaveText(
      `Opening balance ${figureText(bank.openingCents)}, plus money in ${figureText(bank.inCents)}, less money out ${figureText(bank.outCents)}, is the closing balance ${figureText(bank.closingCents)}.`,
    );
    await expect(page.getByRole("alert"), where).toHaveCount(0);

    // The two lists of the books: the count of the endpoint's items, each
    // item's days to the month's last day, and the endpoint's total.
    for (const [name, list] of [
      ["Deposits in transit", answer.deposits_in_transit],
      ["Outstanding payments", answer.outstanding_payments],
    ] as const) {
      const card = cardOf(page, name);
      await expect(card, `${where}: ${name}`).toHaveCount(1);
      if (list.items.length === 0) {
        expect(list.total_cents, `${where}: ${name}`).toBe(0);
        await expect(card.getByText("None.", { exact: true })).toBeVisible();
        await expect(card.getByRole("table")).toHaveCount(0);
        continue;
      }
      await expect(card.locator(".list-count"), `${where}: ${name}`).toHaveText(
        list.items.length === 1 ? "1 item" : `${list.items.length} items`,
      );
      const rows = card.locator("tbody tr");
      await expect(rows, `${where}: ${name}`).toHaveCount(list.items.length);
      expect(
        await rows.locator("td:nth-child(3)").allTextContents(),
        `${where}: ${name}`,
      ).toEqual(
        list.items.map((item) => String(daysTo(item.entry_date, LAST_DAY))),
      );
      expect(
        (await rows.locator("td:nth-child(4)").allTextContents()).map(centsOf),
        `${where}: ${name}`,
      ).toEqual(list.items.map((item) => item.amount_cents));
      await expect(card.locator("tfoot td.number").last()).toHaveText(
        tableText(list.total_cents),
      );
    }
    // No line of the bank is unmatched in a reconciled month.
    expect(unmatched, where).toHaveLength(0);
    await expect(
      cardOf(page, "Bank lines not matched").getByText("None.", {
        exact: true,
      }),
    ).toBeVisible();

    // The rules, as the browser computes them. In the sum: a single rule
    // above "Adjusted bank balance" and above "Difference", and a double
    // rule under "Difference", over the figure and not over the label.
    expectRules(
      await cellsOf(sum),
      ink,
      { single: ["Adjusted bank balance"], double: ["Difference"] },
      `${where}: the sum`,
    );
    // In the list of outstanding payments and in the statement: both
    // rules on the figures of the row "Total", and on no other cell.
    for (const name of ["Outstanding payments", "Statement"]) {
      expectRules(
        await cellsOf(page.getByRole("table", { name })),
        ink,
        { single: [], double: ["Total"] },
        `${where}: ${name}`,
      );
    }
  }

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U6-22: after `make check` the balance sheet of the first association for February 2025 is one table with the funds side by side: every account on a row of its name with the endpoint's amount in its own fund's column and a dash in the other's, the six other rows with each fund's figure, and the total column the two added; its rules are drawn over the figures alone; the tabs are links, so that a statement has an address and Back returns; every row of the income statement holds the endpoint's figures, with each difference the actual less the budget; and in a column a figure in parentheses ends where one without does;
// fails_when=an account's amount stands in the other fund's column or in both, a figure differs from the endpoint's, a total across is not the two added, a rule is missing, too narrow, drawn across a row's label or under a row that is no final total, a press on a tab leads to another address or Back does not return, the address opened afresh does not mark its tab, the income statement's net income has no double rule, a figure of the income statement differs from the endpoint's or a difference is not the actual less the budget, or the last digits of a column do not stand in one place;
// no_claim=Chromium only; the admin; one association and one month; each fund's own figures are the endpoint's answer, which `verify_statements` holds to the second oracle; how the table looks is judged from the photographs.
test("the balance sheet holds the funds side by side with a total, and a tab has an address", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const { funds } = await ask<{ funds: Fund[] }>(
    page,
    `/api${under}/balance-sheet?period=${PERIOD}`,
  );
  expect(funds.map((fund) => fund.name)).toEqual([
    "Operating fund",
    "Reserve fund",
  ]);

  await page.goto(`${under}/statements`);
  await expect(heading(page, "Statements")).toBeVisible();
  await expectUnderTheHeader(page, "the balance sheet");
  await expect(heading(page, "Balance sheet", 2)).toBeVisible();
  await expect(page.locator(".statement-view .sheet-line")).toHaveText([
    "As of February 28, 2025",
    "Amounts in US dollars",
  ]);
  const ink = await inkOf(page);
  const sheet = page.getByRole("table", { name: "Balance sheet", exact: true });
  await expect(page.getByRole("table")).toHaveCount(1);
  await expect(sheet.locator("thead th")).toHaveText([
    "Account",
    ...funds.map((fund) => fund.name),
    "Total",
  ]);

  // Every row of the table, by its name: its figures in the order of the
  // funds, and its total.
  const rows = await cellsOf(sheet);
  const byName = new Map<string, string[]>();
  for (const row of rows.filter((cells) => cells.length > 1)) {
    const name = row[0]?.text ?? "";
    expect(byName.has(name), `${name} stands once`).toBe(false);
    byName.set(
      name,
      row.slice(1).map((cell) => cell.text),
    );
  }
  // Every account of every fund: the endpoint's amount in its own fund's
  // column, a dash in the other's, and the same amount as its total.
  let accounts = 0;
  funds.forEach((fund, at) => {
    for (const account of [
      ...fund.assets,
      ...fund.liabilities,
      ...fund.fund_balance.accounts,
    ]) {
      const expected = funds.map((_, other) =>
        other === at ? tableText(account.amount_cents) : DASH,
      );
      expect(byName.get(account.name), account.name).toEqual([
        ...expected,
        tableText(account.amount_cents),
      ]);
      accounts += 1;
    }
  });
  // The six other rows: each fund's own figure, and the two added.
  const others: [string, (fund: Fund) => number][] = [
    ["Total assets", (fund) => fund.total_assets_cents],
    ["Total liabilities", (fund) => fund.total_liabilities_cents],
    [
      "Results of earlier years",
      (fund) => fund.fund_balance.prior_years_net_cents,
    ],
    [
      "Net income, year to date",
      (fund) => fund.fund_balance.net_income_ytd_cents,
    ],
    ["Fund balance, end of month", (fund) => fund.fund_balance.end_cents],
    [
      "Total liabilities and fund balance",
      (fund) => fund.total_liabilities_and_fund_balance_cents,
    ],
  ];
  for (const [name, of] of others) {
    const cents = funds.map(of);
    expect(byName.get(name), name).toEqual([
      ...cents.map(tableText),
      tableText(cents.reduce((total, each) => total + each, 0)),
    ]);
  }
  // The table holds those rows and no other, and the total of the assets
  // is the figure of the spec.
  expect(byName.size).toBe(accounts + others.length);
  expect(byName.get("Total assets")?.[funds.length]).toBe("1,097,450.87");
  await expect(page.getByText("In balance", { exact: true })).toHaveCount(1);
  await expect(page.getByRole("alert")).toHaveCount(0);

  // The rules, as the browser computes them: a single rule above the four
  // totals, a double rule under the two that must agree, over the figures
  // and not over a row's label, and neither on an account's row.
  expectRules(
    rows,
    ink,
    {
      single: ["Total liabilities", "Fund balance, end of month"],
      double: ["Total assets", "Total liabilities and fund balance"],
    },
    "the balance sheet",
  );

  // A press on a tab leads to that statement's address, and Back returns
  // to the balance sheet.
  const tabs = statementTabs(page);
  const marked = tabs.locator('a[aria-current="page"]');
  await expect(tabs.getByRole("link")).toHaveText([
    "Balance sheet",
    "Income statement",
    "Owners' balances by age",
    "Vendors' bills by age",
    "Check register",
    "General ledger",
  ]);
  await expect(marked).toHaveText(["Balance sheet"]);
  await tabs
    .getByRole("link", { name: "Income statement", exact: true })
    .click();
  await expect(page).toHaveURL(/period=2025-02&view=income-statement$/);
  await expect(heading(page, "Income statement", 2)).toBeVisible();
  await expect(marked).toHaveText(["Income statement"]);
  const income = page.url();
  await page.goBack();
  await expect(page).toHaveURL(new RegExp(`${under}/statements$`));
  await expect(heading(page, "Balance sheet", 2)).toBeVisible();
  await expect(marked).toHaveText(["Balance sheet"]);
  // That address, opened afresh, shows that tab marked.
  await page.goto(income);
  await expect(heading(page, "Income statement", 2)).toBeVisible();
  await expect(marked).toHaveText(["Income statement"]);

  // The income statement: a single rule above the two totals and a double
  // rule under the net income, for each fund.
  for (const fund of funds) {
    const table = page.getByRole("table", { name: fund.name, exact: true });
    await expect(table).toBeVisible();
    expectRules(
      await cellsOf(table),
      ink,
      { single: ["Total revenue", "Total expenses"], double: ["Net income"] },
      `the income statement, ${fund.name}`,
    );
  }

  // The income statement's figures: each row holds what the endpoint sends
  // for the month and for the year so far, and each difference is the
  // actual less the budget, worked out here a second time.
  const answered = await ask<{ funds: IncomeFund[] }>(
    page,
    `/api${under}/income-statement?period=${PERIOD}`,
  );
  expect(answered.funds.map((fund) => fund.name)).toEqual(
    funds.map((fund) => fund.name),
  );
  const expenses = new Map<string, string[]>();
  for (const fund of answered.funds) {
    const shown = new Map(
      (
        await cellsOf(page.getByRole("table", { name: fund.name, exact: true }))
      ).map((row): [string, string[]] => [
        row[0]?.text ?? "",
        row.slice(1).map((cell) => cell.text),
      ]),
    );
    const expected: [string, IncomeFigures][] = [
      ...fund.revenue_accounts.map((account): [string, IncomeFigures] => [
        account.name,
        account,
      ]),
      ["Total revenue", fund.revenue],
      ...fund.expense_accounts.map((account): [string, IncomeFigures] => [
        account.name,
        account,
      ]),
      ["Total expenses", fund.expenses],
      ["Net income", fund.net],
    ];
    expect([...shown.keys()], fund.name).toEqual(
      expected.map(([name]) => name),
    );
    for (const [name, figures] of expected) {
      expect(shown.get(name), `${fund.name}: ${name}`).toEqual([
        tableText(figures.month_actual_cents),
        tableText(figures.month_budget_cents),
        tableText(figures.month_actual_cents - figures.month_budget_cents),
        tableText(figures.ytd_actual_cents),
        tableText(figures.ytd_budget_cents),
        tableText(figures.ytd_actual_cents - figures.ytd_budget_cents),
        tableText(figures.annual_budget_cents),
      ]);
    }
    expenses.set(fund.name, shown.get("Total expenses")?.slice(0, 3) ?? []);
  }
  // The month's expenses against their budget, as the spec gives them: the
  // operating fund 0.20 under, in parentheses, and the reserve fund, which
  // spent nothing, a dash against its budget.
  expect(expenses.get("Operating fund")).toEqual([
    "61,610.36",
    "61,610.56",
    "(0.20)",
  ]);
  expect(expenses.get("Reserve fund")).toEqual([
    DASH,
    "11,797.98",
    "(11,797.98)",
  ]);

  // In the operating fund's column of the month's differences, a figure
  // in parentheses and one without end at the same place: the closing
  // parenthesis hangs to the right of it.
  const ends = await page
    .getByRole("table", { name: "Operating fund", exact: true })
    .locator("tbody tr td:nth-child(4), tfoot tr td:nth-child(4)")
    .evaluateAll((cells) =>
      cells.flatMap((cell) => {
        // The last digit of the cell's text, wherever it stands in it.
        const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
        let last: { node: Node; at: number } | null = null;
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          const text = node.textContent ?? "";
          for (let at = 0; at < text.length; at += 1) {
            if (/\d/.test(text[at] ?? "")) {
              last = { node, at };
            }
          }
        }
        if (last === null) {
          return [];
        }
        const range = document.createRange();
        range.setStart(last.node, last.at);
        range.setEnd(last.node, last.at + 1);
        return [
          {
            text: cell.textContent ?? "",
            right: range.getBoundingClientRect().right,
          },
        ];
      }),
    );
  const inParentheses = ends.filter((end) => end.text.startsWith("("));
  const without = ends.filter((end) => !end.text.startsWith("("));
  expect(inParentheses.length).toBeGreaterThanOrEqual(1);
  expect(without.length).toBeGreaterThanOrEqual(1);
  const place = without[0]?.right ?? Number.NaN;
  for (const end of ends) {
    expect(Math.abs(end.right - place), end.text).toBeLessThanOrEqual(0.5);
  }

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U6-23 and the look's rule for paper: a printed statement is the association's name, the statement's heading with its lines, and its table with its verdict, and nothing that is of the screen alone: no navigation, no tabs of the association, no title, no tabs of the statements, no link to another month, no field and no pill; its table's heading rows are printed on each page it runs over and its foot once, and no row is cut;
// fails_when=under print media, on the balance sheet or on owners' balances by age, the header's name, the statement's heading, a line under it, its table or its verdict is hidden, the side navigation, the association's tabs, the page's title, the tabs of the statements, a link of the month, the month's field or the pill is shown, a link is visible in `main`, the table's card keeps its border or its shadow or still scrolls, the heading rows are not a header group, the foot is left a footer group, or a row may be cut in two;
// no_claim=Chromium only; print is read in what a browser computes under print media, not on paper; what Chromium repeats on a printed page was looked at once, in a PDF, and is recorded in the progress file.
test("on paper a statement is its heading, its lines and its table, under the association's name", async ({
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

  for (const [view, title, table, verdict] of [
    ["balance-sheet", "Balance sheet", "Balance sheet", "In balance"],
    [
      "receivables",
      "Owners' balances by age",
      "Owners' balances by age",
      "Agrees with the books",
    ],
  ] as const) {
    await page.emulateMedia({ media: "screen" });
    await page.goto(`${under}/statements?period=${PERIOD}&view=${view}`);
    const sheet = page.getByRole("table", { name: table, exact: true });
    await expect(sheet).toBeVisible();
    await expectUnderTheHeader(page, title);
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
      header.getByRole("link", { name: "Change association", exact: true }),
    ];
    for (const part of ofTheScreen) {
      await expect(part, title).toBeVisible();
    }
    await expect(main.locator("h1")).toHaveText("Statements");
    await expect(main.locator("a.month-link")).toHaveText([
      "Previous month",
      "Next month",
    ]);
    await expect(main.locator(".period-status")).toHaveText("Closed");
    const card = sheet.locator("xpath=..");
    await expect(card).toHaveClass("table-card");

    // On paper.
    await page.emulateMedia({ media: "print" });
    await expectUnderTheHeader(page, `${title} on paper`);
    await expect(heading(page, title, 2), title).toBeVisible();
    const lines = page.locator(".statement-view .sheet-line");
    await expect(lines).toHaveText([
      "As of February 28, 2025",
      "Amounts in US dollars",
    ]);
    for (let at = 0; at < 2; at += 1) {
      await expect(lines.nth(at), title).toBeVisible();
    }
    await expect(sheet, title).toBeVisible();
    await expect(sheet.locator("tfoot tr"), title).toBeVisible();
    await expect(main.getByText(verdict, { exact: true }), title).toBeVisible();
    for (const part of ofTheScreen) {
      await expect(part, title).toBeHidden();
    }
    await expect(main.getByRole("link"), title).toHaveCount(0);
    // The table's card is no card and does not scroll; its heading rows
    // are a header group and its foot a group of rows; and no row of it
    // is cut in two.
    expect(
      await card.evaluate((element) => {
        const style = getComputedStyle(element);
        return [style.overflowX, style.boxShadow, style.borderTopWidth];
      }),
      title,
    ).toEqual(["visible", "none", "0px"]);
    expect(
      await sheet.evaluate((element) => ({
        head: getComputedStyle(element.querySelector("thead") as Element)
          .display,
        foot: getComputedStyle(element.querySelector("tfoot") as Element)
          .display,
        rows: [
          ...new Set(
            Array.from(element.querySelectorAll("tr")).map(
              (row) => getComputedStyle(row).breakInside,
            ),
          ),
        ],
      })),
      title,
    ).toEqual({
      head: "table-header-group",
      foot: "table-row-group",
      rows: ["avoid"],
    });
  }

  await page.emulateMedia({ media: "screen" });
  // On a screen the foot is a table's foot again.
  expect(
    await page
      .getByRole("table", { name: "Owners' balances by age", exact: true })
      .evaluate(
        (element) =>
          getComputedStyle(element.querySelector("tfoot") as Element).display,
      ),
  ).toBe("table-footer-group");
  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U6-24 and the look's rule for small windows: a person can read both pages on a telephone: the document is no wider than the window on the Bank page of each account and on each of the four statements, the balance sheet with its funds side by side scrolls inside its card and never moves the page, and the tabs of the statements wrap and do not scroll;
// fails_when=at 390 by 844 the document is wider than the window on the Bank page of an account or on one of the four tabs, the balance sheet's card does not scroll or is no wider inside than outside, the tabs of the statements scroll, or a tab is cut off by the window's edge;
// no_claim=Chromium only; one size of window; the admin; at this width the balance sheet's names scroll away with its figures.
test("at 390 by 844 the two pages fit the window, and the balance sheet scrolls inside its card", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const { items: accounts } = await ask<{
    items: { id: string; name: string }[];
  }>(page, `/api${under}/bank-accounts`);
  expect(accounts).toHaveLength(2);

  // The Bank page, for both accounts.
  for (const account of accounts) {
    await page.goto(`${under}/bank?account=${account.id}&period=${PERIOD}`);
    await expect(heading(page, "Bank reconciliation")).toBeVisible();
    await expect(
      page.getByRole("table", { name: "Reconciliation", exact: true }),
    ).toBeVisible();
    await expect(page.locator(".proof")).toHaveCount(1);
    await expectUnderTheHeader(page, account.name);
    await expectNoSidewaysScroll(page, `the bank page, ${account.name}`);
    // The sum fits its card, and both links of the month are in the
    // window.
    expect(
      await page
        .locator(".sum-card")
        .evaluate((card) => card.scrollWidth <= card.clientWidth),
      account.name,
    ).toBe(true);
    for (const name of ["Previous month", "Next month"]) {
      await expect(
        page.getByRole("main").getByRole("link", { name, exact: true }),
      ).toBeInViewport({ ratio: 1 });
    }
  }

  // Each of the four statements.
  const tabs = statementTabs(page);
  for (const [view, title] of [
    ["balance-sheet", "Balance sheet"],
    ["income-statement", "Income statement"],
    ["receivables", "Owners' balances by age"],
    ["payables", "Vendors' bills by age"],
  ] as const) {
    await page.goto(`${under}/statements?period=${PERIOD}&view=${view}`);
    await expect(heading(page, title, 2)).toBeVisible();
    await expect(page.getByRole("table").first()).toBeVisible();
    await expectUnderTheHeader(page, title);
    await expectNoSidewaysScroll(page, title);
    // The tabs wrap and do not scroll, and each is wholly in the window.
    expect(
      await tabs.evaluate((nav) => ({
        overflow: getComputedStyle(nav).overflowX,
        scrolls: nav.scrollWidth > nav.clientWidth,
        wraps: getComputedStyle(nav).flexWrap,
      })),
      title,
    ).toEqual({ overflow: "visible", scrolls: false, wraps: "wrap" });
    await expect(tabs.getByRole("link")).toHaveCount(6);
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
    // The six do not fit one line at this width: they stand on more.
    expect(
      await tabs
        .getByRole("link")
        .evaluateAll(
          (links) =>
            new Set(links.map((link) => link.getBoundingClientRect().top)).size,
        ),
      title,
    ).toBeGreaterThan(1);
  }

  // The balance sheet, with its funds side by side, is wider than its
  // card: the card scrolls, and the page does not.
  await page.goto(`${under}/statements?period=${PERIOD}&view=balance-sheet`);
  const card = page
    .getByRole("table", { name: "Balance sheet", exact: true })
    .locator("xpath=..");
  await expect(card).toHaveClass("table-card");
  expect(
    await card.evaluate((element) => ({
      overflow: getComputedStyle(element).overflowX,
      scrolls: element.scrollWidth > element.clientWidth,
    })),
  ).toEqual({ overflow: "auto", scrolls: true });
  await expectNoSidewaysScroll(page, "the balance sheet");

  expect(made).toEqual(["POST /api/auth/login"]);
});

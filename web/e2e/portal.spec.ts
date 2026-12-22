import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import {
  type Browser,
  expect,
  type Locator,
  type Page,
  test,
} from "@playwright/test";

// The synthetic company at full scale for seed 1, after
// scripts/check_month_close.sh has replayed the events of `assoc-001`
// through a day and closed its months. The test reads the files the replay
// read, which the `e2e` service sees at /repo, and works out from them the
// unit that owes the most and the unit with the largest credit, and what
// each owner must read. It gives those two owners a login, so it passes
// once for each database `make check` builds.
//
// Each owner also follows the link of their home to the page of where the
// assessments go (docs/specs/m3-4-where-the-assessments-go.md). That
// script adopted the world's budget for 2025 and closed January and
// February: the association has one budget, so the page has no year
// before to set beside it, and its column "So far" runs through February.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
// An association in which neither owner owns a home, and which has no
// budget in this database.
const OTHER_ASSOCIATION_KEY = "assoc-002";
const MANAGER_EMAIL = "manager1@example.com";
// The columns of the owners table that the test reads.
const EMAIL_COLUMN = 2;
const ACCESS_COLUMN = 3;
const LINK_START = "/portal/activate#token=";
// The fiscal year the page shows, which runs from January to December,
// and its latest closed month.
const YEAR = "2025";
const CLOSED_MONTH = "2025-02";
const MONTHS_OF_A_YEAR = 12;
// The words of the page that the test finds things by.
const DUES_LINK = "Where the assessments go";
const BACK = "Back to your homes";
const NOT_AVAILABLE = "This page is not available.";
const NO_BUDGET_OF_THAT_YEAR = "No budget is on record for that year.";
const BUDGET_SENTENCE =
  "Budget for 2025, adopted on Jan 1, 2025. Amounts in US dollars.";
const SO_FAR_SENTENCE =
  "The column So far is what the books hold through February 2025, the latest closed month of 2025.";

type World = {
  associations: {
    key: string;
    name: string;
    // The figures the world's budget is worked out from.
    assessment_cents_2025: number;
    reserve_cents_2025: number;
    operating_spend_percent: number;
    opening_reserve_cash_cents: number;
    reserve_interest_bps: number;
    operating_bank_fee_cents: number;
  }[];
  units: { key: string; association: string; label: string; street: string }[];
  persons: { key: string; full_name: string; email: string }[];
  ownerships: { unit: string; persons: string[]; start_date: string }[];
};

type WorldEvent = {
  type: string;
  date: string;
  association: string;
  unit: string;
  amount_cents: number;
  // Of an assessment: the part of the amount billed for the reserve fund.
  reserve_cents?: number;
};

/** What the staff's income statement of a month holds of an account or of
 * a total, as far as the test reads it. */
type IncomeFigures = { ytd_actual_cents: number };
type IncomeAccount = IncomeFigures & { name: string };
type IncomeStatement = {
  funds: {
    name: string;
    revenue_accounts: IncomeAccount[];
    expense_accounts: IncomeAccount[];
    revenue: IncomeFigures;
    expenses: IncomeFigures;
  }[];
};

/** One table of the page of where the assessments go, as the test expects
 * it: its lines by the account's name, each with the cells after the
 * name, and the cells of its row of totals. */
type DuesTable = {
  fund: string;
  caption: string;
  lines: { name: string; cells: string[] }[];
  total: string[];
};

/** What both owners must read on the page of where the assessments go,
 * and where they are refused. */
type Dues = {
  associationId: string;
  associationName: string;
  // An association neither owner owns a home in.
  otherAssociationId: string;
  otherAssociationName: string;
  tables: DuesTable[];
  // What was billed to each home for the year, in sentences, by unit key.
  billed: Map<string, string[]>;
};

// The trades of the world's budget, as server/world/budget.py lists them:
// nine paid from the operating fund and three from the reserve fund, each
// with an expense account of its own.
const OPERATING_TRADES = [
  "landscaping",
  "pool",
  "janitorial",
  "pest_control",
  "plumbing",
  "electrical",
  "hvac",
  "general_handyman",
  "tree_service",
];
const RESERVE_TRADES = ["roofing", "painting", "paving"];

// The world's chart is the same for every association
// (server/ledger/chart.py): each fund's revenue accounts and its expense
// accounts in code order, by the name a page shows and the role the
// world's budget names the account by. Sixteen accounts in all. The page's
// own rows are held to these names, in this order.
const CHART: {
  fund: string;
  comesIn: [name: string, role: string][];
  paysFor: [name: string, role: string][];
}[] = [
  {
    fund: "Operating fund",
    comesIn: [["Assessments", "operating_assessment_revenue"]],
    paysFor: [
      ["Landscaping", "expense_landscaping"],
      ["Pool", "expense_pool"],
      ["Janitorial", "expense_janitorial"],
      ["Pest control", "expense_pest_control"],
      ["Plumbing", "expense_plumbing"],
      ["Electrical", "expense_electrical"],
      ["Heating and cooling", "expense_hvac"],
      ["General repairs", "expense_general_handyman"],
      ["Tree service", "expense_tree_service"],
      ["Bank fees", "expense_bank_fees"],
    ],
  },
  {
    fund: "Reserve fund",
    comesIn: [
      ["Reserve assessments", "reserve_assessment_revenue"],
      ["Interest income", "reserve_interest_income"],
    ],
    paysFor: [
      ["Roofing", "expense_roofing"],
      ["Painting", "expense_painting"],
      ["Paving", "expense_paving"],
    ],
  },
];

/** One owner the test follows: their home and what they must read. */
type Home = {
  unitKey: string;
  label: string;
  street: string;
  fullName: string;
  email: string;
  balanceCents: number;
  // The unit's charges and payments through `T`.
  documents: number;
};

function readWorld(): World {
  return JSON.parse(readFileSync(`${WORLD_DIR}/world.json`, "utf8"));
}

/** `T`: the latest day the association's events were replayed through. */
function replayedThrough(): string {
  const report: { association: string; through: string }[] = JSON.parse(
    readFileSync(`${WORLD_DIR}/replay-report.json`, "utf8"),
  );
  const days = report
    .filter((run) => run.association === ASSOCIATION_KEY)
    .map((run) => run.through)
    .sort();
  const latest = days[days.length - 1];
  expect(latest, "assoc-001 has a run in replay-report.json").toBeTruthy();
  return latest ?? "";
}

/**
 * The unit of the association that owes the most at `through` and the unit
 * with the largest credit, the lowest key winning a tie, each with the
 * first person of its ownership. A unit's balance is its assessments less
 * its payments dated on or before that day. Dates are written YYYY-MM-DD,
 * so they compare as text.
 */
function mostOwedAndMostCredit(world: World, through: string): [Home, Home] {
  const balances = new Map<string, number>();
  const documents = new Map<string, number>();
  for (const unit of world.units) {
    if (unit.association === ASSOCIATION_KEY) {
      balances.set(unit.key, 0);
      documents.set(unit.key, 0);
    }
  }
  const lines = readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8").split("\n");
  for (const line of lines) {
    // An event of the association has its key in the line.
    if (!line.includes(`"${ASSOCIATION_KEY}"`)) {
      continue;
    }
    const event: WorldEvent = JSON.parse(line);
    if (event.association !== ASSOCIATION_KEY || event.date > through) {
      continue;
    }
    const sign =
      event.type === "assessment_due"
        ? 1
        : event.type === "payment_received"
          ? -1
          : 0;
    if (sign !== 0) {
      balances.set(
        event.unit,
        (balances.get(event.unit) ?? 0) + sign * event.amount_cents,
      );
      documents.set(event.unit, (documents.get(event.unit) ?? 0) + 1);
    }
  }
  // By key, so that of two units with one figure the lowest key is first.
  const keys = [...balances.keys()].sort();
  let owed = keys[0] ?? "";
  let credit = keys[0] ?? "";
  for (const key of keys) {
    if ((balances.get(key) ?? 0) > (balances.get(owed) ?? 0)) {
      owed = key;
    }
    if ((balances.get(key) ?? 0) < (balances.get(credit) ?? 0)) {
      credit = key;
    }
  }
  const homeOf = (unitKey: string): Home => {
    const unit = world.units.find((entry) => entry.key === unitKey);
    const ownership = world.ownerships.find((entry) => entry.unit === unitKey);
    const person = world.persons.find(
      (entry) => entry.key === ownership?.persons[0],
    );
    expect(unit && person, `unit ${unitKey} has an owner`).toBeTruthy();
    return {
      unitKey,
      label: unit?.label ?? "",
      street: unit?.street ?? "",
      fullName: person?.full_name ?? "",
      email: person?.email ?? "",
      balanceCents: balances.get(unitKey) ?? 0,
      documents: documents.get(unitKey) ?? 0,
    };
  };
  return [homeOf(owed), homeOf(credit)];
}

/** Integer cents as "1,234.56", by string arithmetic of the test's own. */
function dollars(cents: number): string {
  const digits = String(Math.abs(cents)).padStart(3, "0");
  const whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${whole}.${digits.slice(-2)}`;
}

/** An amount as a cell of the page of where the assessments go writes it:
 * the digits, "0.00" for a zero and a hyphen before an amount below zero. */
function amountText(cents: number): string {
  return `${cents < 0 ? "-" : ""}${dollars(cents)}`;
}

/**
 * A whole number divided by another and rounded down, as `//` divides
 * where neither is negative: what is left over is taken off first, so the
 * division comes out even and no fraction is ever made.
 */
function wholeDivide(dividend: number, divisor: number): number {
  expect(
    Number.isSafeInteger(dividend) && dividend >= 0 && divisor > 0,
    `${dividend} and ${divisor} are whole numbers that are held exactly`,
  ).toBe(true);
  return (dividend - (dividend % divisor)) / divisor;
}

/**
 * The monthly cents of the association's budget for 2025 for each of
 * sixteen account roles, by the world's own rule, written out here from
 * the table under "The world's budget" in
 * docs/specs/m1-8-budgets-statements.md; server/world/budget.py is the
 * copy the adoption used. With `U` the association's units, `a` its
 * monthly assessment and `r` the reserve share of it: the operating
 * assessments are `U × (a − r)` and the reserve assessments `U × r`;
 * interest is a month of the bank's rate, written in hundredths of a
 * percent a year, on the opening reserve cash; the bank's fee is the
 * bank's fee; each of the nine operating trades gets a ninth of the share
 * of the operating income the association plans to spend; and each of the
 * three reserve trades a sixth of the reserve income. Every division
 * rounds down, and every figure is a whole number of cents.
 */
function worldBudget(world: World): Map<string, number> {
  const association = world.associations.find(
    (entry) => entry.key === ASSOCIATION_KEY,
  );
  expect(association, "assoc-001 is in world.json").toBeTruthy();
  const figure = (
    name:
      | "assessment_cents_2025"
      | "reserve_cents_2025"
      | "operating_spend_percent"
      | "opening_reserve_cash_cents"
      | "reserve_interest_bps"
      | "operating_bank_fee_cents",
  ): number => {
    const value = association?.[name];
    expect(Number.isSafeInteger(value), `${name} of assoc-001`).toBe(true);
    return value ?? 0;
  };
  const units = world.units.filter(
    (unit) => unit.association === ASSOCIATION_KEY,
  ).length;
  const reserve = figure("reserve_cents_2025");
  const operatingIncome = units * (figure("assessment_cents_2025") - reserve);
  const reserveIncome = units * reserve;
  const operatingTrade = wholeDivide(
    wholeDivide(operatingIncome * figure("operating_spend_percent"), 100),
    OPERATING_TRADES.length,
  );
  // The reserve fund plans to spend half of its income, over its trades.
  const reserveTrade = wholeDivide(reserveIncome, 2 * RESERVE_TRADES.length);
  return new Map<string, number>([
    ["operating_assessment_revenue", operatingIncome],
    ["reserve_assessment_revenue", reserveIncome],
    [
      "reserve_interest_income",
      wholeDivide(
        figure("opening_reserve_cash_cents") * figure("reserve_interest_bps"),
        MONTHS_OF_A_YEAR * 10_000,
      ),
    ],
    ["expense_bank_fees", figure("operating_bank_fee_cents")],
    ...OPERATING_TRADES.map((trade): [string, number] => [
      `expense_${trade}`,
      operatingTrade,
    ]),
    ...RESERVE_TRADES.map((trade): [string, number] => [
      `expense_${trade}`,
      reserveTrade,
    ]),
  ]);
}

/** The year-to-date figure of an account or of a total of the staff's
 * income statement, which must be there and a whole number of cents. */
function soFarOf(figures: IncomeFigures | undefined, what: string): number {
  const cents = figures?.ytd_actual_cents;
  expect(Number.isSafeInteger(cents), `${what}, year to date`).toBe(true);
  return cents ?? 0;
}

/**
 * The four tables both owners must read: for each fund what comes in and
 * what it pays for. A line's budget is twelve times the monthly figure of
 * the world's rule for its account, and a table's is the sum of its
 * lines', worked out here. A line's "So far" is the year-to-date figure of
 * the staff's income statement for the account of that name in that fund,
 * and a table's is the statement's own total of the fund's revenue or of
 * its expenses: those are the product's figures, which
 * scripts/check_month_close.sh has held to the world's files.
 */
function duesTables(world: World, statement: IncomeStatement): DuesTable[] {
  const monthly = worldBudget(world);
  // The rule gives sixteen roles, and the chart names each of them once.
  expect([...monthly.keys()].sort()).toEqual(
    CHART.flatMap(({ comesIn, paysFor }) => [...comesIn, ...paysFor])
      .map(([, role]) => role)
      .sort(),
  );
  expect(monthly.size).toBe(16);
  const tables: DuesTable[] = [];
  for (const { fund, comesIn, paysFor } of CHART) {
    const books = statement.funds.filter((entry) => entry.name === fund);
    expect(books, `the income statement has one ${fund}`).toHaveLength(1);
    const parts: [
      caption: string,
      accounts: [name: string, role: string][],
      held: IncomeAccount[],
      total: IncomeFigures | undefined,
    ][] = [
      [
        "What comes in",
        comesIn,
        books[0]?.revenue_accounts ?? [],
        books[0]?.revenue,
      ],
      [
        "What it pays for",
        paysFor,
        books[0]?.expense_accounts ?? [],
        books[0]?.expenses,
      ],
    ];
    for (const [caption, accounts, held, total] of parts) {
      const where = `${fund}, ${caption}`;
      // The statement lists the chart's accounts by these names, and no
      // other, so each name finds one account of the fund.
      expect(
        held.map((account) => account.name),
        where,
      ).toEqual(accounts.map(([name]) => name));
      let budgetTotal = 0;
      const lines = accounts.map(([name, role]) => {
        const budget = MONTHS_OF_A_YEAR * (monthly.get(role) ?? 0);
        budgetTotal += budget;
        const soFar = soFarOf(
          held.find((account) => account.name === name),
          `${where}: ${name}`,
        );
        return { name, cells: [amountText(budget), amountText(soFar)] };
      });
      tables.push({
        fund,
        caption,
        lines,
        total: [
          amountText(budgetTotal),
          amountText(soFarOf(total, `${where}: the total`)),
        ],
      });
    }
  }
  return tables;
}

/** The association's assessments of the world's events that are due in
 * the year and dated on or before `through`. Dates are written
 * YYYY-MM-DD, so they compare as text, and a day of the year begins with
 * the year. */
function assessmentsOfTheYear(through: string): WorldEvent[] {
  return (
    readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8")
      .split("\n")
      // An event of the association has its key in the line.
      .filter(
        (line) =>
          line.includes(`"${ASSOCIATION_KEY}"`) &&
          line.includes('"assessment_due"'),
      )
      .map((line): WorldEvent => JSON.parse(line))
      .filter(
        (event) =>
          event.association === ASSOCIATION_KEY &&
          event.type === "assessment_due" &&
          event.date.startsWith(`${YEAR}-`) &&
          event.date <= through,
      )
  );
}

/** The part of an assessment that was billed for the reserve fund, which
 * every assessment of the world's events states. */
function reservePartOf(event: WorldEvent): number {
  const cents = event.reserve_cents;
  expect(Number.isSafeInteger(cents), "an assessment's reserve part").toBe(
    true,
  );
  return cents ?? 0;
}

/**
 * What the page must say was billed to a home for the year: the home's
 * assessments as groups of one amount and one reserve part, in the order
 * of each group's earliest day, then of its amount, then of its reserve
 * part, with a sentence for each. A group of one reads "1 assessment", and
 * a group with no reserve part says nothing of the reserve fund. The
 * world's owners own from the year's first day, so no sentence says since
 * when.
 */
function billedSentences(home: Home, assessments: WorldEvent[]): string[] {
  const groups = new Map<
    string,
    { amount: number; reserve: number; count: number; first: string }
  >();
  for (const event of assessments) {
    if (event.unit !== home.unitKey) {
      continue;
    }
    const reserve = reservePartOf(event);
    const key = `${event.amount_cents}:${reserve}`;
    const group = groups.get(key);
    if (group === undefined) {
      groups.set(key, {
        amount: event.amount_cents,
        reserve,
        count: 1,
        first: event.date,
      });
    } else {
      group.count += 1;
      if (event.date < group.first) {
        group.first = event.date;
      }
    }
  }
  if (groups.size === 0) {
    return [`Nothing has been billed to home ${home.label} for ${YEAR}.`];
  }
  return [...groups.values()]
    .sort((one, other) =>
      one.first !== other.first
        ? one.first < other.first
          ? -1
          : 1
        : one.amount - other.amount || one.reserve - other.reserve,
    )
    .map((group) => {
      const count =
        group.count === 1 ? "1 assessment" : `${group.count} assessments`;
      const reserve =
        group.reserve === 0
          ? ""
          : `, $${dollars(group.reserve)} of each for the reserve fund`;
      return `Billed to home ${home.label} for ${YEAR}: ${count} of $${dollars(group.amount)} each${reserve}.`;
    });
}

/** The id an association of the world has in this database, from the file
 * the loader wrote beside the world. */
function associationIdOf(key: string): string {
  const map: { associations: Record<string, string> } = JSON.parse(
    readFileSync(`${WORLD_DIR}/id-map.json`, "utf8"),
  );
  const id = map.associations[key] ?? "";
  expect(id, `${key} is in id-map.json`).toMatch(/^[0-9a-f-]{36}$/);
  return id;
}

/**
 * The staff's income statement of the latest closed month, asked in a
 * staff session of its own: a browser context that signs in as the manager
 * as `openOwners` does, asks the one reading and is closed. No owner's
 * session is used for it.
 */
async function staffIncomeStatement(
  browser: Browser,
  associationId: string,
): Promise<IncomeStatement> {
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(process.env.HA_STAFF_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
  const address = `/api/associations/${associationId}/income-statement?period=${CLOSED_MONTH}`;
  const response = await page.request.get(address);
  expect(response.status(), address).toBe(200);
  const statement: IncomeStatement = await response.json();
  await context.close();
  return statement;
}

/** Sign in as the manager and open the association's owners page. */
async function openOwners(browser: Browser, name: string): Promise<Page> {
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(process.env.HA_STAFF_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
  const association = page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
  await expect(association).toHaveCount(1);
  // Into the association by its name, the row's link, and to its owners
  // by the tab.
  await association.getByRole("link", { name, exact: true }).click();
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Owners", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/owners$/);
  // By its exact name: the header above the tabs holds a heading of the
  // association's name, and "Taylor Homeowners Association" holds the word.
  await expect(
    page.getByRole("heading", { name: "Owners", exact: true }),
  ).toBeVisible();
  return page;
}

/** The sign-in address of the manager's company, as the owners page shows
 * it under its heading: this site, and /portal/signin/<company id>. */
async function signInAddressOn(manager: Page): Promise<string> {
  const line = manager.locator(".owners-address");
  await expect(line).toHaveText(/^Owners sign in at \S+$/);
  const address = (await line.locator("span").textContent()) ?? "";
  const origin = new URL(manager.url()).origin;
  expect(address).toMatch(/\/portal\/signin\/[0-9a-f-]{36}$/);
  expect(address.startsWith(`${origin}/portal/signin/`)).toBe(true);
  return address;
}

/** The row of a unit and its owner, pressing "Load more" until it is
 * shown. */
async function ownerRow(page: Page, home: Home): Promise<Locator> {
  const rows = page.locator("tbody tr");
  const row = rows
    .filter({ has: page.getByRole("cell", { name: home.label, exact: true }) })
    .filter({
      has: page.getByRole("cell", { name: home.fullName, exact: true }),
    });
  await expect(rows.first()).toBeVisible();
  while ((await row.count()) === 0) {
    const shown = await rows.count();
    // With no further page the owner is not in the list, and this fails.
    await page.getByRole("button", { name: "Load more" }).click();
    await expect(rows).not.toHaveCount(shown);
  }
  await expect(row).toHaveCount(1);
  return row;
}

/** What the owner's page must say of the home, whatever today's date is. */
function sentenceOf(home: Home): RegExp {
  const amount = dollars(home.balanceCents).replace(/[.,]/g, "\\$&");
  const start = home.balanceCents > 0 ? "You owe" : "You have a credit of";
  return new RegExp(
    `^${start} \\$${amount} as of [A-Z][a-z]{2} \\d{1,2}, \\d{4}\\.$`,
  );
}

/** The heading of a home on the owner's page: its street without the zeros
 * at its front, which the stored street has. */
function headingOf(home: Home): string {
  return home.street.replace(/^0+(?=[1-9])/, "");
}

/** The owner's page shows the home, the figure, and one activity row for
 * each of the unit's charges and payments. */
async function expectHome(page: Page, home: Home) {
  await expect(page).toHaveURL(/\/portal$/);
  const section = page.locator("section").filter({
    has: page.getByRole("heading", {
      name: headingOf(home),
      exact: true,
    }),
  });
  await expect(section).toHaveCount(1);
  await expect(section.locator(".portal-balance")).toHaveText(sentenceOf(home));
  const loadMore = section.getByRole("button", {
    name: "Show earlier activity",
  });
  await expect(section.locator("tbody tr").first()).toBeVisible();
  while ((await loadMore.count()) > 0) {
    const shown = await section.locator("tbody tr").count();
    await loadMore.click();
    await expect(section.locator("tbody tr")).not.toHaveCount(shown);
  }
  // Every ownership of the world began with its books, so nothing is
  // brought forward: the rows are the unit's documents and no more.
  await expect(section.locator("tbody tr")).toHaveCount(home.documents);
  await expect(section.getByText("Balance brought forward")).toHaveCount(0);
}

/** The table of one fund of the page of where the assessments go: in the
 * section the fund's name heads, named by its caption. */
function duesTable(page: Page, fund: string, caption: string): Locator {
  return page
    .getByRole("main")
    .locator("section")
    .filter({
      has: page.getByRole("heading", { name: fund, exact: true, level: 2 }),
    })
    .getByRole("table", { name: caption, exact: true });
}

/**
 * The page of where the assessments go shows the year 2025 of the owner's
 * association: its heading and the association's name, what it says of
 * the year and of the owner's home, and each fund's two tables line by
 * line, with the columns of one budget and a closed month and no other.
 */
async function expectTheYear(page: Page, home: Home, dues: Dues) {
  const main = page.getByRole("main");
  await expect(
    main.getByRole("heading", { name: DUES_LINK, exact: true, level: 1 }),
  ).toBeVisible();
  // The page's heading and one for each fund, and no other.
  await expect(main.getByRole("heading")).toHaveText([
    DUES_LINK,
    ...CHART.map(({ fund }) => fund),
  ]);
  await expect(
    main.getByText(dues.associationName, { exact: true }),
  ).toBeVisible();
  // What the page says of the year, and then of the home: a sentence for
  // each group of what was billed, and none that says since when.
  const billed = dues.billed.get(home.unitKey) ?? [];
  expect(billed.length, `what was billed to ${home.unitKey}`).toBeGreaterThan(
    0,
  );
  await expect(main.locator(".dues-lines p")).toHaveText([
    BUDGET_SENTENCE,
    SO_FAR_SENTENCE,
    ...billed,
  ]);

  await expect(main.getByRole("table")).toHaveCount(dues.tables.length);
  for (const expected of dues.tables) {
    const where = `${expected.fund}, ${expected.caption}`;
    const table = duesTable(page, expected.fund, expected.caption);
    await expect(table, where).toHaveCount(1);
    await expect(table.getByRole("columnheader"), where).toHaveText([
      "Account",
      `Budget ${YEAR}`,
      "So far",
    ]);
    // The names of the page's own rows are the chart's, in its order.
    const rows = table.locator("tbody tr");
    await expect(rows.locator("td:first-child"), where).toHaveText(
      expected.lines.map((line) => line.name),
    );
    // Each line is found by its account's name, and holds the budget of
    // the year and what the books hold so far.
    for (const line of expected.lines) {
      const row = rows.filter({
        has: page.getByRole("cell", { name: line.name, exact: true }),
      });
      await expect(row, `${where}: ${line.name}`).toHaveCount(1);
      await expect(row.getByRole("cell"), `${where}: ${line.name}`).toHaveText([
        line.name,
        ...line.cells,
      ]);
    }
    await expect(
      table.locator("tfoot tr").getByRole("cell"),
      `${where}: Total`,
    ).toHaveText(["Total", ...expected.total]);
  }

  // The association has one budget in this database: no year before
  // stands beside it, there is no change to show and no year to choose.
  await expect(
    main.getByRole("columnheader", { name: "Change", exact: true }),
  ).toHaveCount(0);
  await expect(
    main.getByRole("columnheader", { name: "Budget 2024", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("navigation", { name: "Year", exact: true }),
  ).toHaveCount(0);
  await expect(main.getByRole("link")).toHaveText([BACK]);
}

/** The page of an association the owner owns no home in: one sentence and
 * the link back, and nothing of the association or of a budget. */
async function expectNotAvailable(page: Page, dues: Dues) {
  const main = page.getByRole("main");
  await expect(main.locator("p")).toHaveText([NOT_AVAILABLE, BACK]);
  await expect(page.locator("main > *")).toHaveCount(2);
  await expect(main.getByRole("link")).toHaveText([BACK]);
  await expect(page.getByRole("heading")).toHaveCount(0);
  await expect(page.getByRole("table")).toHaveCount(0);
  for (const name of [dues.otherAssociationName, dues.associationName]) {
    await expect(page.getByText(name)).toHaveCount(0);
  }
  await expect(page.getByText(NO_BUDGET_OF_THAT_YEAR)).toHaveCount(0);
}

/**
 * From the owner's home to the page of where the assessments go, and
 * back: the owner follows the link of their home and reads the year 2025;
 * is refused the page of an association they own no home in, whatever
 * year the address names; is told that their own association has no
 * budget of 2024, and led from there to the latest; and returns to their
 * home, signed in as before.
 */
async function readWhereTheAssessmentsGo(page: Page, home: Home, dues: Dues) {
  const main = page.getByRole("main");
  const own = `/portal/associations/${dues.associationId}/assessments`;
  const other = `/portal/associations/${dues.otherAssociationId}/assessments`;
  const section = main.locator("section").filter({
    has: page.getByRole("heading", {
      name: headingOf(home),
      exact: true,
    }),
  });
  // The link stands in the home's own section, in `main`, and leads to
  // the page of the home's association with no year named.
  const link = section.getByRole("link", { name: DUES_LINK, exact: true });
  await expect(link).toHaveCount(1);
  await link.click();
  await expect(page).toHaveURL(new RegExp(`${own}$`));
  await expectTheYear(page, home, dues);

  // An association the owner owns no home in. With a year named too:
  // this database holds no budget of that association, a hosted copy
  // holds one of 2025, and the answer is the same and says nothing of a
  // year.
  for (const address of [other, `${other}?first_month=${YEAR}-01`]) {
    await page.goto(address);
    await expectNotAvailable(page, dues);
  }

  // A year the owner's own association has no budget of: the page says
  // so, and its link leads to the latest budget, the page of 2025.
  await page.goto(`${own}?first_month=2024-01`);
  await expect(main.locator("p")).toHaveText([
    NO_BUDGET_OF_THAT_YEAR,
    "The latest budget",
    BACK,
  ]);
  await expect(page.locator("main > *")).toHaveCount(3);
  await expect(page.getByRole("heading")).toHaveCount(0);
  await expect(page.getByRole("table")).toHaveCount(0);
  await main
    .getByRole("link", { name: "The latest budget", exact: true })
    .click();
  await expect(page).toHaveURL(new RegExp(`${own}$`));
  await expectTheYear(page, home, dues);

  // Back to the home, which reads as it did.
  await main.getByRole("link", { name: BACK, exact: true }).click();
  await expect(page).toHaveURL(/\/portal$/);
  await expect(section).toHaveCount(1);
  await expect(section.locator(".portal-balance")).toHaveText(sentenceOf(home));
}

/**
 * One owner, from the invite to the balance: the manager invites them and
 * reads the link; in a browser of their own the owner opens it, sets a
 * password, reads their home and where the assessments of its association
 * go, signs out and signs in again.
 */
async function inviteAndRead(
  browser: Browser,
  manager: Page,
  home: Home,
  signInAddress: string,
  dues: Dues,
) {
  const row = await ownerRow(manager, home);
  await expect(row.locator("td").nth(EMAIL_COLUMN)).toHaveText(home.email);
  await expect(row.locator("td").nth(ACCESS_COLUMN)).toHaveText("No login");
  await row.getByRole("button", { name: "Invite", exact: true }).click();
  const field = row.getByLabel("Sign-up link");
  await expect(field).toBeVisible();
  const link = await field.inputValue();
  // Compared without being shown: a link must never be in a test's output.
  const origin = new URL(manager.url()).origin;
  expect(
    link.startsWith(`${origin}${LINK_START}`) &&
      link.length > origin.length + LINK_START.length + 40,
    "the field holds a sign-up link of this site",
  ).toBe(true);
  await expect(row.getByRole("alert")).toHaveCount(0);
  await expect(row.locator("td").nth(ACCESS_COLUMN)).toHaveText(
    /^Invited, link expires [A-Z][a-z]{2} \d{1,2}, \d{4}$/,
  );
  await expect(
    row.getByText(
      /^Give this link to the owner\. It works once and expires on /,
    ),
  ).toBeVisible();

  // The owner, in a browser with no cookies. The password is made up here
  // and never shown.
  const password = `e2e-${randomUUID()}`;
  const context = await browser.newContext();
  const page = await context.newPage();
  // Opened so that a failure says only that it failed: the error of a
  // navigation names its address, and the address is the link.
  const opened = await page.goto(link).then(
    () => true,
    () => false,
  );
  expect(opened, "the sign-up link opens").toBe(true);
  await expect(
    page.getByRole("heading", { name: `Set a password for ${home.email}` }),
  ).toBeVisible();
  // The token is no longer in the address. Compared without being shown:
  // if it were still there, the address would be the link.
  await expect
    .poll(() => page.url() === `${origin}/portal/activate`, {
      message: "the address is /portal/activate, with no token after it",
    })
    .toBe(true);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByLabel("Repeat password").fill(password);
  await page.getByRole("button", { name: "Set password" }).click();
  await expectHome(page, home);
  await expect(page.getByText(home.fullName, { exact: true })).toBeVisible();
  // The owner's page leads to the address to come back to: their company's.
  await expect(
    page.getByRole("link", { name: "Bookmark your sign-in page", exact: true }),
  ).toHaveAttribute("href", new URL(signInAddress).pathname);

  // From the home to the page of where the assessments go, and back.
  await readWhereTheAssessmentsGo(page, home, dues);

  // A second tab of the same browser, which shares the owner's session
  // and shows the owner's home (C2-16). It is opened at the portal's own
  // address: it is shown no link and handed no password.
  const otherTab = await context.newPage();
  await otherTab.goto("/portal");
  await expectHome(otherTab, home);
  await expect(otherTab.getByRole("banner")).toContainText(home.fullName);

  // Signed out, the page shown is the sign-in page of that company, and
  // /portal leads to it too.
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(signInAddress);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  // The second tab was told, and arrives at that sign-in page by itself:
  // nothing was pressed in it.
  await expect(otherTab).toHaveURL(signInAddress);
  await expect(
    otherTab.getByRole("heading", { name: "Sign in" }),
  ).toBeVisible();
  await expect(otherTab.getByRole("banner")).toHaveCount(0);
  await otherTab.close();
  await page.goto("/portal");
  await expect(page).toHaveURL(signInAddress);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();

  // Signed in again with the email and the password: the same figure.
  await page.getByLabel("Email").fill(home.email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expectHome(page, home);

  // An owner's session opens nothing of the staff app: its pages lead to
  // the staff sign-in page.
  await page.goto("/associations");
  await expect(page).toHaveURL(/\/signin$/);
  expect(new URL(page.url()).pathname).toBe("/signin");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await context.close();
}

/**
 * The statement's year-to-date figures of the two assessment accounts are
 * what the world's events billed through the closed month: the operating
 * share of each assessment, and its reserve share. On those two lines the
 * column "So far" is so held to the world's own files as well, and not to
 * the product alone. A month is the first seven characters of a day.
 */
function expectAssessmentsAsBilled(
  statement: IncomeStatement,
  assessments: WorldEvent[],
) {
  let operating = 0;
  let reserve = 0;
  for (const event of assessments) {
    if (event.date.slice(0, 7) <= CLOSED_MONTH) {
      reserve += reservePartOf(event);
      operating += event.amount_cents - reservePartOf(event);
    }
  }
  expect(operating).toBeGreaterThan(0);
  expect(reserve).toBeGreaterThan(0);
  const held = (fund: string, name: string) =>
    soFarOf(
      statement.funds
        .find((entry) => entry.name === fund)
        ?.revenue_accounts.find((account) => account.name === name),
      `${fund}: ${name}`,
    );
  expect(held("Operating fund", "Assessments")).toBe(operating);
  expect(held("Reserve fund", "Reserve assessments")).toBe(reserve);
}

// protects=a manager can invite an owner and the owner can set a password, sign in and read the right balance, in a real browser; and (criterion 12 of docs/specs/m3-4-where-the-assessments-go.md) each owner follows the link of their home to the page of where the assessments go, reads the budget of 2025 line by line, what the books hold so far through February 2025 and what was billed to their home, finds no year before, is refused the page of an association they own no home in, and returns to their home; and (C2-16 of docs/specs/c2-a-second-round-of-repairs.md) a second tab of the owner's browser that shows the home arrives at the company's sign-in page by itself when Sign out is pressed in the first;
// fails_when=any step of P1-24 fails; or the home's section lacks the link, or it leads elsewhere; the page lacks its heading, the association's name or one of its sentences, or says another; a table's rows are not the chart's accounts by name and in order, a line's budget is not twelve times the monthly figure of the world's rule or a total not the sum of its lines, a line's or a total's So far is not the staff's income statement's year-to-date figure of February 2025, or that statement's two assessment lines are not what the world's events billed; a sentence of what was billed differs from the home's assessments in the world's events, or says since when; a table has a column Change or Budget 2024, or the page a navigation Year; the page of an association the owner owns no home in shows anything but "This page is not available." and the link back, also with a year named; a year their own association has no budget of is not told so, or its link does not lead to the page of 2025; or the link back does not lead to the home; or the second tab still shows the owner's home, or stands at another address than the company's sign-in page, after the first tab signed out;
// no_claim=Chromium only; two owners; one association. The budget's figures and what was billed are worked out here from world.json and events.jsonl, by the world's rule written out a second time. The column So far is held to the product's own figure, the staff's income statement, which this test does not work out again but for the two assessment lines: scripts/check_month_close.sh holds that statement to the world's files. The database has one budget for the association, so a year before, a change and the choice of a year are not met here: the photographs' file draws them from made-up values. An owner who came inside the year or after it, a home with nothing billed and a year with no closed month are not met either. The second tab is a second page of one browser context, opened at the portal's own address and closed before the step ends: a sign-in in another tab, and a browser with no BroadcastChannel, are the page tests'.
test("a manager invites two owners, who set a password and read their balance", async ({
  browser,
}) => {
  expect(process.env.HA_STAFF_PASSWORD, "HA_STAFF_PASSWORD").toBeTruthy();
  const world = readWorld();
  const name =
    world.associations.find((entry) => entry.key === ASSOCIATION_KEY)?.name ??
    "";
  expect(name).toBeTruthy();
  const through = replayedThrough();
  const [owes, inCredit] = mostOwedAndMostCredit(world, through);
  // The world has both: a unit that owes and a unit in credit, two homes
  // of two people.
  expect(owes.balanceCents).toBeGreaterThan(0);
  expect(inCredit.balanceCents).toBeLessThan(0);
  expect(owes.unitKey).not.toBe(inCredit.unitKey);
  expect(owes.email).not.toBe(inCredit.email);
  expect(owes.documents).toBeGreaterThan(0);
  expect(inCredit.documents).toBeGreaterThan(0);

  // Where the assessments go. Of the world's homes each of the two people
  // owns that one, and has owned it from the first day of 2025 or before:
  // the page speaks of one home, says nothing of since when, and the
  // other association is one neither owns a home in.
  const otherName =
    world.associations.find((entry) => entry.key === OTHER_ASSOCIATION_KEY)
      ?.name ?? "";
  expect(otherName).toBeTruthy();
  expect(otherName).not.toBe(name);
  for (const home of [owes, inCredit]) {
    const person =
      world.ownerships.find((entry) => entry.unit === home.unitKey)
        ?.persons[0] ?? "";
    const owned = world.ownerships.filter((entry) =>
      entry.persons.includes(person),
    );
    expect(
      owned.map((entry) => entry.unit),
      `the homes of the owner of ${home.unitKey}`,
    ).toEqual([home.unitKey]);
    expect(
      (owned[0]?.start_date ?? "") <= `${YEAR}-01-01`,
      `${home.unitKey} is owned from the year's first day`,
    ).toBe(true);
    expect(owned[0]?.start_date).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  }
  const assessments = assessmentsOfTheYear(through);
  const associationId = associationIdOf(ASSOCIATION_KEY);
  const statement = await staffIncomeStatement(browser, associationId);
  expectAssessmentsAsBilled(statement, assessments);
  const dues: Dues = {
    associationId,
    associationName: name,
    otherAssociationId: associationIdOf(OTHER_ASSOCIATION_KEY),
    otherAssociationName: otherName,
    tables: duesTables(world, statement),
    billed: new Map(
      [owes, inCredit].map((home): [string, string[]] => [
        home.unitKey,
        billedSentences(home, assessments),
      ]),
    ),
  };
  expect(dues.otherAssociationId).not.toBe(dues.associationId);

  const manager = await openOwners(browser, name);
  const signInAddress = await signInAddressOn(manager);
  await inviteAndRead(browser, manager, owes, signInAddress, dues);
  await inviteAndRead(browser, manager, inCredit, signInAddress, dues);

  // Back as the manager, with the list fetched anew: both have a login.
  await manager.reload();
  await expect(
    manager.getByRole("heading", { name: "Owners", exact: true }),
  ).toBeVisible();
  for (const home of [owes, inCredit]) {
    const row = await ownerRow(manager, home);
    await expect(row.locator("td").nth(ACCESS_COLUMN)).toHaveText("Active");
    await expect(
      row.getByRole("button", { name: "Reset link", exact: true }),
    ).toBeVisible();
  }
  await manager.context().close();
});

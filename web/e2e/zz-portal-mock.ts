// An owner's home with no owner behind it: every request the page makes to
// /api/portal/ is answered here, by the test itself, with made-up values.
// Nothing is asked of the server about an owner, and no command is issued.
// The photographs and the small-window test both draw the page this way.
// The page of where the assessments of the home's association go
// (docs/specs/m3-4-where-the-assessments-go.md) is answered here too, with
// two years, so that it has a year before and a change to show.
import type { Page } from "@playwright/test";

const COMPANY_ID = "01960000-0000-7000-8000-00000000000a";
const UNIT_ID = "01960000-0000-7000-8000-0000000000b1";
const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";

export const OWNER_NAME = "Casey Morgan";
export const COMPANY_NAME = "Alder Management";
/** The heading of the one home: its street. */
export const HOME_HEADING = "114 Alder Way";
export const BALANCE_SENTENCE = "You owe $347.00 as of Feb 28, 2025.";
/** The association of the one home, as the home and the page of where its
 * assessments go both name it. */
export const ASSOCIATION_NAME = "Alder Homeowners Association";

const ME = {
  person: { id: "01960000-0000-7000-8000-0000000000c1", full_name: OWNER_NAME },
  email: "casey@example.com",
  company: { id: COMPANY_ID, name: COMPANY_NAME },
};

// One home. What was owed before the owner's first day, and three charges
// and three payments since: the home owes one assessment.
const UNITS = {
  as_of: "2025-02-28",
  items: [
    {
      unit: {
        id: UNIT_ID,
        label: "114",
        street: "114 Alder Way",
        city: "Springfield",
        postal_code: "00000",
      },
      association: {
        id: ASSOCIATION_ID,
        name: ASSOCIATION_NAME,
      },
      owned_since: "2024-11-15",
      has_ledger: true,
      balance_cents: 34700,
      brought_forward_cents: 34700,
    },
  ],
};

const ACTIVITY = {
  items: [
    {
      date: "2025-02-01",
      kind: "charge",
      description: "Assessment 2025-02",
      amount_cents: 34700,
    },
    {
      date: "2025-01-12",
      kind: "payment",
      description: "Payment by check",
      amount_cents: 34700,
    },
    {
      date: "2025-01-01",
      kind: "charge",
      description: "Assessment 2025-01",
      amount_cents: 34700,
    },
    {
      date: "2024-12-09",
      kind: "payment",
      description: "Payment by bank transfer",
      amount_cents: 34700,
    },
    {
      date: "2024-12-01",
      kind: "charge",
      description: "Assessment 2024-12",
      amount_cents: 34700,
    },
    {
      date: "2024-11-20",
      kind: "payment",
      description: "Payment by card",
      amount_cents: 34700,
    },
  ],
  next_cursor: null,
};

/** The activity with another amount in its newest charge. */
export function withLargeCharge(cents: number) {
  return {
    ...ACTIVITY,
    items: ACTIVITY.items.map((item, place) =>
      place === 0 ? { ...item, amount_cents: cents } : item,
    ),
  };
}

// What the owner asked: two questions and one request to change the home,
// so that the card of the home shows three states.
const QUESTIONS = {
  items: [
    {
      id: "01960000-0000-7000-8000-0000000000d2",
      unit: { id: UNIT_ID, label: "114" },
      asked_on: "2025-02-26",
      text: "When is the pool open this year, and do I need a new key for the gate?",
      state: "with_staff",
      answer: null,
      person_asked: false,
      may_ask_for_a_person: false,
      reply: null,
    },
    {
      id: "01960000-0000-7000-8000-0000000000d1",
      unit: { id: UNIT_ID, label: "114" },
      asked_on: "2025-01-20",
      text: "How do I pay by bank transfer?",
      state: "answered",
      answer: null,
      person_asked: false,
      may_ask_for_a_person: false,
      reply: { text: "Use the form we sent you.", day: "2025-01-21" },
    },
  ],
  next_cursor: null,
  suggested: [],
};
const CHANGES = {
  items: [
    {
      id: "01960000-0000-7000-8000-0000000000e1",
      unit: { id: UNIT_ID, label: "114", street: "114 Alder Way" },
      association: { id: ASSOCIATION_ID, name: ASSOCIATION_NAME },
      kind: "fence",
      text: "A cedar fence, six feet high, along the back of the lot.",
      sent_on: "2025-02-10",
      state: "approved_with_conditions",
      follows_sent_on: null,
      sent_again_on: null,
      may_send_again: false,
      corrects_shown_on: null,
      decision: {
        decided_by: "committee",
        decided_on: "2025-02-20",
        recorded_on: "2025-02-21",
        text: "Stain it in a natural color.",
        section: null,
      },
    },
  ],
  next_cursor: null,
};

// --- Where the assessments go ---------------------------------------------
//
// The reading of `GET /api/portal/associations/{id}/assessments`, in the
// shape `PortalDuesOut` of web/src/api/schema.d.ts has, written out here as
// the other answers of this file are: no browser file imports from `src`.
// The association has a budget of 2024 and one of 2025. With no year named
// 2025 is in view: 2024 stands beside it, with a change on each line, and
// March 2025 is its latest closed month. Under `?first_month=2024-01` the
// year 2024 is in view, which has no year before it and is closed through
// December. Every amount is made up, in whole cents.

/** The four figures of a line or of a total. */
type Figures = {
  budget_cents: number;
  previous_budget_cents: number | null;
  change_cents: number | null;
  so_far_cents: number | null;
};
type Line = Figures & { code: string; name: string };

/** An account of the made-up chart with what it holds in each of the two
 * years: its budget, and what the books hold through the year's latest
 * closed month. */
type Account = {
  code: string;
  name: string;
  budget2024: number;
  budget2025: number;
  soFar2024: number;
  soFar2025: number;
};

// Two funds, named as the world names them. The budget of 2025 is above
// that of 2024 on some lines and below it on others in every table, and
// the same on a line of each table of what a fund pays for; and Pool
// holds an amount below zero so far in 2025, a refund that came to more
// than was spent.
const FUNDS: {
  code: string;
  name: string;
  comesIn: Account[];
  paysFor: Account[];
}[] = [
  {
    code: "operating",
    name: "Operating fund",
    comesIn: [
      {
        code: "4000",
        name: "Assessments",
        budget2024: 18720000,
        budget2025: 19468800,
        soFar2024: 18720000,
        soFar2025: 4867200,
      },
      {
        code: "4100",
        name: "Clubhouse rental",
        budget2024: 360000,
        budget2025: 300000,
        soFar2024: 342500,
        soFar2025: 45000,
      },
    ],
    paysFor: [
      {
        code: "6100",
        name: "Landscaping",
        budget2024: 5400000,
        budget2025: 5760000,
        soFar2024: 5385000,
        soFar2025: 1440000,
      },
      {
        code: "6110",
        name: "Pool",
        budget2024: 2400000,
        budget2025: 2160000,
        soFar2024: 2412650,
        soFar2025: -15000,
      },
      {
        code: "6120",
        name: "Janitorial",
        budget2024: 1800000,
        budget2025: 1800000,
        soFar2024: 1800000,
        soFar2025: 450000,
      },
      {
        code: "6230",
        name: "General repairs",
        budget2024: 3000000,
        budget2025: 3300000,
        soFar2024: 2874310,
        soFar2025: 912345,
      },
      {
        code: "6300",
        name: "Bank fees",
        budget2024: 36000,
        budget2025: 36000,
        soFar2024: 36000,
        soFar2025: 9000,
      },
    ],
  },
  {
    code: "reserve",
    name: "Reserve fund",
    comesIn: [
      {
        code: "4500",
        name: "Reserve assessments",
        budget2024: 6240000,
        budget2025: 6489600,
        soFar2024: 6240000,
        soFar2025: 1622400,
      },
      {
        code: "4600",
        name: "Interest income",
        budget2024: 480000,
        budget2025: 420000,
        soFar2024: 455120,
        soFar2025: 101234,
      },
    ],
    paysFor: [
      {
        code: "7100",
        name: "Roofing",
        budget2024: 2000000,
        budget2025: 2500000,
        soFar2024: 1950000,
        soFar2025: 0,
      },
      {
        code: "7200",
        name: "Painting",
        budget2024: 1200000,
        budget2025: 900000,
        soFar2024: 1187500,
        soFar2025: 300000,
      },
      {
        code: "7300",
        name: "Paving",
        budget2024: 800000,
        budget2025: 800000,
        soFar2024: 0,
        soFar2025: 0,
      },
    ],
  },
];

/** An account's line in the year in view: 2025 with 2024 before it and the
 * change between the two, or 2024 with no year before. */
function lineOf(account: Account, year: 2024 | 2025): Line {
  const { code, name } = account;
  return year === 2025
    ? {
        code,
        name,
        budget_cents: account.budget2025,
        previous_budget_cents: account.budget2024,
        change_cents: account.budget2025 - account.budget2024,
        so_far_cents: account.soFar2025,
      }
    : {
        code,
        name,
        budget_cents: account.budget2024,
        previous_budget_cents: null,
        change_cents: null,
        so_far_cents: account.soFar2024,
      };
}

/** A figure of every line added up; null where the lines hold none. */
function sumOf(figures: (number | null)[]): number | null {
  let sum = 0;
  for (const figure of figures) {
    if (figure === null) {
      return null;
    }
    sum += figure;
  }
  return sum;
}

/** The total of a table: each of its figures is the sum of its lines' own,
 * worked out here from the lines, so that no total can stand apart from
 * what it adds up. */
function totalOf(lines: Line[]): Figures {
  return {
    budget_cents: sumOf(lines.map((line) => line.budget_cents)) ?? 0,
    previous_budget_cents: sumOf(
      lines.map((line) => line.previous_budget_cents),
    ),
    change_cents: sumOf(lines.map((line) => line.change_cents)),
    so_far_cents: sumOf(lines.map((line) => line.so_far_cents)),
  };
}

/** The funds of the year in view, each with its two tables' lines and
 * their totals. */
function fundsOf(year: 2024 | 2025) {
  return FUNDS.map((fund) => {
    const comesIn = fund.comesIn.map((account) => lineOf(account, year));
    const paysFor = fund.paysFor.map((account) => lineOf(account, year));
    return {
      code: fund.code,
      name: fund.name,
      comes_in: comesIn,
      comes_in_total: totalOf(comesIn),
      pays_for: paysFor,
      pays_for_total: totalOf(paysFor),
    };
  });
}

const DUES_YEARS = [
  { first_month: "2024-01", last_month: "2024-12" },
  { first_month: "2025-01", last_month: "2025-12" },
];

/** The reading with one of the two years in view. The owner's first day
 * of the home is inside 2024 and before 2025: of 2024 the home was billed
 * once since that day, and of 2025 in two groups, three charges with a
 * part for the reserve fund and one charge with none. */
function duesOf(year: 2024 | 2025) {
  return {
    association: { id: ASSOCIATION_ID, name: ASSOCIATION_NAME },
    years: DUES_YEARS,
    year:
      year === 2025
        ? {
            first_month: "2025-01",
            last_month: "2025-12",
            adopted_on: "2024-11-18",
            previous: { first_month: "2024-01" },
            through: {
              label: "2025-03",
              first_day: "2025-03-01",
              last_day: "2025-03-31",
            },
            funds: fundsOf(2025),
          }
        : {
            first_month: "2024-01",
            last_month: "2024-12",
            adopted_on: "2023-11-20",
            previous: null,
            through: {
              label: "2024-12",
              first_day: "2024-12-01",
              last_day: "2024-12-31",
            },
            funds: fundsOf(2024),
          },
    homes: [
      {
        unit: { id: UNIT_ID, label: "114" },
        owned_since: "2024-11-15",
        charges:
          year === 2025
            ? [
                { amount_cents: 34700, reserve_cents: 8675, count: 3 },
                { amount_cents: 12000, reserve_cents: 0, count: 1 },
              ]
            : [{ amount_cents: 34700, reserve_cents: 8675, count: 1 }],
      },
    ],
  };
}

/** What the page says of the year 2025 and of the home, under its links:
 * every sentence, in the page's order. */
export const DUES_SENTENCES = [
  "Budget for 2025, adopted on Nov 18, 2024. Amounts in US dollars.",
  "The column So far is what the books hold through March 2025, the latest closed month of 2025.",
  "Billed to home 114 for 2025: 3 assessments of $347.00 each, $86.75 of each for the reserve fund.",
  "Billed to home 114 for 2025: 1 assessment of $120.00 each.",
];

/** The table of the year 2025 that holds a change above zero, one below
 * and one of zero, and an amount below zero so far: where it stands, and
 * three of its lines as the page writes them, the account's name and then
 * Budget 2025, Budget 2024, Change and So far. */
export const DUES_TABLE = {
  fund: "Operating fund",
  caption: "What it pays for",
  rows: [
    ["Landscaping", "57,600.00", "54,000.00", "+3,600.00", "14,400.00"],
    ["Pool", "21,600.00", "24,000.00", "-2,400.00", "-150.00"],
    ["Janitorial", "18,000.00", "18,000.00", "0.00", "4,500.00"],
  ],
};

/**
 * Answer every request to /api/portal/ on this page from the values above.
 * A request the page was not expected to make is answered 500, which the
 * page shows as a failure, so that it cannot pass unseen. The one answer
 * that is neither is a year the association has no budget of, which the
 * server answers 404.
 */
export async function answerPortal(page: Page): Promise<void> {
  await page.route("**/api/portal/**", async (route) => {
    const request = route.request();
    const address = new URL(request.url());
    const path = address.pathname;
    let status = 200;
    let body: unknown = null;
    if (request.method() === "GET" && path === "/api/portal/me") {
      body = ME;
    } else if (request.method() === "GET" && path === "/api/portal/units") {
      body = UNITS;
    } else if (
      request.method() === "GET" &&
      path === `/api/portal/units/${UNIT_ID}/activity`
    ) {
      body = ACTIVITY;
    } else if (request.method() === "GET" && path === "/api/portal/questions") {
      body = QUESTIONS;
    } else if (
      request.method() === "GET" &&
      path === "/api/portal/architectural-requests"
    ) {
      body = CHANGES;
    } else if (
      request.method() === "GET" &&
      path === `/api/portal/associations/${ASSOCIATION_ID}/assessments`
    ) {
      // The year in view is the one the address names, and 2025 where it
      // names none.
      const firstMonth = address.searchParams.get("first_month");
      if (firstMonth === null || firstMonth === "2025-01") {
        body = duesOf(2025);
      } else if (firstMonth === "2024-01") {
        body = duesOf(2024);
      } else {
        status = 404;
        body = { detail: "No budget of that year" };
      }
    }
    if (body === null) {
      await route.fulfill({
        status: 500,
        contentType: "application/json",
        body: JSON.stringify({ detail: "not answered by the test" }),
      });
      return;
    }
    await route.fulfill({
      status,
      contentType: "application/json",
      body: JSON.stringify(body),
    });
  });
}

// An owner's home with no owner behind it: every request the page makes to
// /api/portal/ is answered here, by the test itself, with made-up values.
// Nothing is asked of the server about an owner, and no command is issued.
// The photographs and the small-window test both draw the page this way.
import type { Page } from "@playwright/test";

const COMPANY_ID = "01960000-0000-7000-8000-00000000000a";
const UNIT_ID = "01960000-0000-7000-8000-0000000000b1";

export const OWNER_NAME = "Casey Morgan";
export const COMPANY_NAME = "Alder Management";
/** The heading of the one home: its label and its street. */
export const HOME_HEADING = "114, 114 Alder Way";
export const BALANCE_SENTENCE = "You owe $347.00 as of 2025-02-28.";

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
        id: "01960000-0000-7000-8000-0000000000a1",
        name: "Alder Homeowners Association",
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

/**
 * Answer every request to /api/portal/ on this page from the values above.
 * A request the page was not expected to make is answered 500, which the
 * page shows as a failure, so that it cannot pass unseen.
 */
export async function answerPortal(page: Page): Promise<void> {
  await page.route("**/api/portal/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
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
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(body),
    });
  });
}

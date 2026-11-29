import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { Route, Routes } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import {
  ADMIN,
  associationRow,
  json,
  noContent,
  renderAt,
  stubFetch,
} from "../test/helpers";
import { Associations } from "./Associations";
import { Bank } from "./Bank";
import bankSource from "./Bank.tsx?raw";
import monthControlSource from "./MonthControl.tsx?raw";
import { Statements } from "./Statements";
import statementsSource from "./Statements.tsx?raw";
import sheetsSource from "./statementSheets.tsx?raw";
import { TrialBalance } from "./TrialBalance";

type BankAccount = components["schemas"]["BankAccountOut"];
type Period = components["schemas"]["PeriodOut"];
type Reconciliation = components["schemas"]["ReconciliationOut"];
type Line = components["schemas"]["BankLineOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const OPERATING_ID = "01960000-0000-7000-8000-0000000000b1";
const RESERVE_ID = "01960000-0000-7000-8000-0000000000b2";
const PAGE = `/associations/${ASSOCIATION_ID}/bank`;
const ACCOUNTS_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`;
const PERIODS_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/periods`;
const OPERATING_ROUTE = `GET /api/bank-accounts/${OPERATING_ID}/reconciliation`;
const RESERVE_ROUTE = `GET /api/bank-accounts/${RESERVE_ID}/reconciliation`;

const ACCOUNTS: BankAccount[] = [
  {
    id: OPERATING_ID,
    name: "Operating account",
    opened_on: "2025-01-01",
    account: { code: "1000", name: "Operating cash" },
    fund: { code: "operating", name: "Operating fund" },
  },
  {
    id: RESERVE_ID,
    name: "Reserve account",
    opened_on: "2025-01-01",
    account: { code: "1500", name: "Reserve cash" },
    fund: { code: "reserve", name: "Reserve fund" },
  },
];

// The months of the tests are of 2025: January and March end on the 31st,
// and February on the 28th.
function period(label: string, closed: boolean): Period {
  return {
    label,
    first_day: `${label}-01`,
    last_day: `${label}-${label.endsWith("-02") ? "28" : "31"}`,
    status: closed ? "closed" : "open",
    closed_at: closed ? "2026-12-01T17:03:11.482913Z" : null,
  };
}

// January and February are closed and March is open, so the latest closed
// month is neither the first of the list nor the last.
const PERIODS = [
  period("2025-01", true),
  period("2025-02", true),
  period("2025-03", false),
];

function line(
  lineNo: number,
  postedDate: string,
  kind: Line["kind"],
  amountCents: number,
  reference: string,
  matched: boolean,
): Line {
  return {
    line_no: lineNo,
    posted_date: postedDate,
    kind,
    direction: kind === "deposit" || kind === "interest" ? "in" : "out",
    amount_cents: amountCents,
    reference,
    description: `${kind} ${reference}`,
    matched,
  };
}

// January of the books of L7-9, reconciled: the statement closes at
// 116,000, the books hold 129,000, 20,000 is in transit and 7,000 is
// outstanding.
function january(): Reconciliation {
  return {
    bank_account: { id: OPERATING_ID, name: "Operating account" },
    association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
    period: period("2025-01", true),
    statement: {
      opening_balance_cents: 100000,
      closing_balance_cents: 116000,
      lines: [
        line(1, "2025-01-11", "deposit", 30000, "DEP-check-2025-01-10", true),
        line(2, "2025-01-24", "check", 12500, "1001", true),
        line(3, "2025-01-31", "fee", 1500, "FEE-2025-01", true),
      ],
    },
    ledger_balance_cents: 129000,
    deposits_in_transit: {
      total_cents: 20000,
      items: [
        {
          entry_date: "2025-01-31",
          memo: "Payment received",
          amount_cents: 20000,
        },
      ],
    },
    outstanding_payments: {
      total_cents: 7000,
      items: [
        {
          entry_date: "2025-01-30",
          memo: "Payment of invoice INV-0002",
          amount_cents: 7000,
        },
      ],
    },
    difference_cents: 0,
    reconciliation: {
      reconciled_at: "2026-12-01T17:03:11.482913Z",
      by: {
        type: "staff",
        id: ADMIN.id,
        email: ADMIN.email,
      },
      current: true,
    },
  };
}

function renderPage(path = PAGE) {
  return renderAt(
    path,
    <Routes>
      <Route path="/associations/:associationId/bank" element={<Bank />} />
    </Routes>,
  );
}

function stubPage(
  reconciliation: (request: Request) => Response,
  accounts: BankAccount[] = ACCOUNTS,
) {
  return stubFetch({
    [ACCOUNTS_ROUTE]: () => json(200, { items: accounts }),
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [OPERATING_ROUTE]: reconciliation,
    [RESERVE_ROUTE]: reconciliation,
  });
}

/** The rows of the sum as [words, figure] pairs, in the order shown. */
function summary(): string[][] {
  const sum = screen.getByRole("table", { name: "Reconciliation" });
  return Array.from(sum.querySelectorAll("tr")).map((row) =>
    Array.from(row.querySelectorAll("td")).map(
      (cell) => cell.textContent ?? "",
    ),
  );
}

/** The card a heading of level 3 stands in. */
function cardOf(heading: string): HTMLElement {
  const card = screen
    .getByRole("heading", { level: 3, name: heading })
    .closest(".table-card");
  expect(card).not.toBeNull();
  return card as HTMLElement;
}

/** The three counts of the statement's lines, as [words, number] pairs. */
function lineCounts(): string[][] {
  return Array.from(
    cardOf("Statement").querySelectorAll("dl.line-counts > div"),
  ).map((part) => [
    part.querySelector("dt")?.textContent ?? "",
    part.querySelector("dd")?.textContent ?? "",
  ]);
}

/** Every body row of a table as the texts of its cells. */
function rowTexts(name: string): string[][] {
  const table = screen.getByRole("table", { name });
  const body = table.querySelector("tbody");
  expect(body).not.toBeNull();
  return within(body as HTMLElement)
    .getAllByRole("row")
    .map((row) =>
      within(row)
        .getAllByRole("cell")
        .map((cell) => cell.textContent ?? ""),
    );
}

function select(label: string): HTMLSelectElement {
  return screen.getByLabelText(label) as HTMLSelectElement;
}

// A reconciled month shows the four figures of L7-9 as rows of the sum, with
// what they come to and the difference, the state, "In balance", what is in
// transit and outstanding under those two headings, nothing under "Bank
// lines not matched", and the statement's lines with their counts.
test("shows the figures, Reconciled, In balance and both tables for a reconciled month", async () => {
  const { seen } = stubPage(() => json(200, january()));
  renderPage(`${PAGE}?period=2025-01`);

  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/bank-accounts/${OPERATING_ID}/reconciliation?period=2025-01`,
  ]);
  expect(
    screen.getByRole("heading", { name: "Bank reconciliation" }),
  ).toBeTruthy();
  // The header above the tabs names the association: the page has no line
  // with the name and no line of links. Its links are those of the month
  // and no other: January is the ledger's first month, so the one link
  // leads to the month after, with the account shown in its address.
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();
  expect(
    screen.getAllByRole("heading").map((heading) => heading.textContent),
  ).not.toContain("Abbott Townhomes");
  expect(
    document.querySelector("h2.association-name, p.page-links"),
  ).toBeNull();
  expect(
    screen
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["Next month", `${PAGE}?account=${OPERATING_ID}&period=2025-02`]]);
  expect(summary()).toEqual([
    ["Statement closing balance", "1,160.00"],
    ["Plus deposits in transit", "200.00"],
    ["Less outstanding payments", "70.00"],
    ["Adjusted bank balance", "1,290.00"],
    ["Balance in the books", "1,290.00"],
    ["Difference", "0.00"],
  ]);
  // Reconciled, with the day in words.
  expect(screen.getByText("Reconciled")).toBeTruthy();
  expect(screen.getByText("on Dec 1, 2026")).toBeTruthy();
  expect(screen.queryByText("Needs reconciling again")).toBeNull();
  expect(screen.queryByText("Not reconciled")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByText("Closed")).toBeTruthy();

  expect(
    within(screen.getByRole("table", { name: "Statement" }))
      .getAllByRole("columnheader")
      .map((header) => header.textContent),
  ).toEqual([
    "Date",
    "Kind",
    "Reference",
    "Description",
    "Money in",
    "Money out",
  ]);
  expect(rowTexts("Statement")).toEqual([
    [
      "Jan 11, 2025",
      "Deposit",
      "DEP-check-2025-01-10",
      "deposit DEP-check-2025-01-10",
      "300.00",
      "",
    ],
    ["Jan 24, 2025", "Check", "1001", "check 1001", "", "125.00"],
    ["Jan 31, 2025", "Fee", "FEE-2025-01", "fee FEE-2025-01", "", "15.00"],
  ]);
  // Every line is matched: the counts say so.
  expect(lineCounts()).toEqual([
    ["Lines of the statement", "3"],
    ["Matched", "3"],
    ["Not matched", "0"],
  ]);
  expect(
    screen
      .getAllByRole("heading", { level: 3 })
      .map((heading) => heading.textContent),
  ).toEqual([
    "Deposits in transit",
    "Outstanding payments",
    "Bank lines not matched",
    "Statement",
  ]);
  // Each item with its day in words and the days from it to the month's
  // last day, the 31st.
  expect(rowTexts("Deposits in transit")).toEqual([
    ["Jan 31, 2025", "Payment received", "0", "200.00"],
  ]);
  expect(rowTexts("Outstanding payments")).toEqual([
    ["Jan 30, 2025", "Payment of invoice INV-0002", "1", "70.00"],
  ]);
  // The sum, the two lists and the statement: no line is unmatched.
  expect(screen.getAllByRole("table")).toHaveLength(4);
});

// A reconciliation the books have moved away from is not "Reconciled",
// though the difference is still zero: a late entry raised the books'
// balance and what is in transit by the same amount.
test("says Needs reconciling again, and not Reconciled, for a stale reconciliation", async () => {
  const stale = january();
  stale.ledger_balance_cents = 134000;
  stale.deposits_in_transit.total_cents = 25000;
  stale.deposits_in_transit.items.unshift({
    entry_date: "2025-01-28",
    memo: "Payment received",
    amount_cents: 5000,
  });
  if (stale.reconciliation) {
    stale.reconciliation.current = false;
  }
  stubPage(() => json(200, stale));
  renderPage(`${PAGE}?period=2025-01`);

  expect(await screen.findByText("Needs reconciling again")).toBeTruthy();
  expect(screen.queryByText("Reconciled")).toBeNull();
  expect(screen.queryByText(/^on /)).toBeNull();
  expect(screen.queryByText("Not reconciled")).toBeNull();
  // The figures still agree.
  expect(screen.getByText("In balance")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(summary()).toEqual([
    ["Statement closing balance", "1,160.00"],
    ["Plus deposits in transit", "250.00"],
    ["Less outstanding payments", "70.00"],
    ["Adjusted bank balance", "1,340.00"],
    ["Balance in the books", "1,340.00"],
    ["Difference", "0.00"],
  ]);
  expect(rowTexts("Deposits in transit")).toEqual([
    ["Jan 28, 2025", "Payment received", "3", "50.00"],
    ["Jan 31, 2025", "Payment received", "0", "200.00"],
  ]);
});

// A month whose figures do not agree and that nobody has reconciled says so,
// with the difference as an alert, and never "In balance".
test("says Not reconciled and Out of balance by, as an alert, when the figures do not agree", async () => {
  const unmatched = january();
  unmatched.reconciliation = null;
  // The fee is not in the books yet, and nothing is matched: both owner
  // payments are in transit and both checks outstanding, each total the
  // sum of its items, and the difference what the sum comes to.
  unmatched.ledger_balance_cents = 130500;
  unmatched.deposits_in_transit = {
    total_cents: 50000,
    items: [
      {
        entry_date: "2025-01-10",
        memo: "Payment received",
        amount_cents: 30000,
      },
      {
        entry_date: "2025-01-31",
        memo: "Payment received",
        amount_cents: 20000,
      },
    ],
  };
  unmatched.outstanding_payments = {
    total_cents: 19500,
    items: [
      {
        entry_date: "2025-01-20",
        memo: "Payment of invoice INV-0001",
        amount_cents: 12500,
      },
      {
        entry_date: "2025-01-30",
        memo: "Payment of invoice INV-0002",
        amount_cents: 7000,
      },
    ],
  };
  unmatched.difference_cents = 16000;
  if (unmatched.statement) {
    for (const each of unmatched.statement.lines) {
      each.matched = false;
    }
  }
  stubPage(() => json(200, unmatched));
  const first = renderPage(`${PAGE}?period=2025-01`);

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Out of balance by 160.00");
  expect(screen.getByText("Not reconciled")).toBeTruthy();
  expect(screen.queryByText("In balance")).toBeNull();
  expect(screen.queryByText("Reconciled")).toBeNull();
  expect(screen.queryByText("Needs reconciling again")).toBeNull();
  // No line is matched: the three stand in the list of those that are not,
  // in the bank's order, and in the counts.
  expect(rowTexts("Bank lines not matched").map((row) => row[2])).toEqual([
    "DEP-check-2025-01-10",
    "1001",
    "FEE-2025-01",
  ]);
  expect(lineCounts()).toEqual([
    ["Lines of the statement", "3"],
    ["Matched", "0"],
    ["Not matched", "3"],
  ]);
  first.unmount();

  // The difference is shown as a positive amount whichever side is larger,
  // and a figure of zero is written out. Another month, so that nothing of
  // the first is shown again.
  const below = january();
  below.period = period("2025-02", true);
  below.reconciliation = null;
  // The books stand 1.50 above the bank, with nothing in transit and
  // nothing outstanding.
  below.ledger_balance_cents = 116150;
  below.difference_cents = -150;
  below.deposits_in_transit = { total_cents: 0, items: [] };
  below.outstanding_payments = { total_cents: 0, items: [] };
  stubPage(() => json(200, below));
  renderPage(`${PAGE}?period=2025-02`);

  expect((await screen.findByRole("alert")).textContent).toBe(
    "Out of balance by 1.50",
  );
  expect(summary().slice(1)).toEqual([
    ["Plus deposits in transit", "0.00"],
    ["Less outstanding payments", "0.00"],
    ["Adjusted bank balance", "1,160.00"],
    ["Balance in the books", "1,161.50"],
    ["Difference", "(1.50)"],
  ]);
  // Nothing in transit, nothing outstanding and every line matched: the
  // three headings stay, with no table under them.
  expect(screen.getAllByText("None.")).toHaveLength(3);
  // The sum and the statement.
  expect(screen.getAllByRole("table")).toHaveLength(2);
});

// A month the bank account has no statement for says so, and shows no
// figure, no state and no table.
test("says No statement for this month. when there is none", async () => {
  const none = january();
  none.period = period("2025-03", false);
  none.statement = null;
  none.difference_cents = null;
  none.reconciliation = null;
  stubPage(() => json(200, none));
  renderPage(`${PAGE}?period=2025-03`);

  expect(await screen.findByText("No statement for this month.")).toBeTruthy();
  expect(screen.getByText("Open")).toBeTruthy();
  expect(select("Account").value).toBe(OPERATING_ID);
  expect(select("Month").value).toBe("2025-03");
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("term")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByText("In balance")).toBeNull();
  expect(screen.queryByText("Not reconciled")).toBeNull();
});

// An association with a ledger and no bank account gets a message, and no
// reconciliation is asked for.
test("says the association has no bank account yet when the list is empty", async () => {
  const { seen } = stubPage(() => json(200, january()), []);
  renderPage();

  expect(
    await screen.findByText("This association has no bank account yet."),
  ).toBeTruthy();
  expect(screen.queryByLabelText("Account")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen().some((request) => request.includes("reconciliation"))).toBe(
    false,
  );
});

// Without ?period= the page shows the latest closed month of the first
// account; the two selects list the accounts and the months, and choosing
// one loads that reconciliation.
test("shows the latest closed month and loads what the selects choose", async () => {
  const { seen } = stubPage((request) => {
    const url = new URL(request.url);
    const asked = url.searchParams.get("period") ?? "";
    const body = january();
    body.period = period(asked, asked !== "2025-03");
    if (url.pathname.includes(RESERVE_ID)) {
      body.bank_account = { id: RESERVE_ID, name: "Reserve account" };
    }
    return json(200, body);
  });
  renderPage();

  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(select("Month").value).toBe("2025-02");
  expect(select("Account").value).toBe(OPERATING_ID);
  expect(
    within(select("Account"))
      .getAllByRole("option")
      .map((option) => option.textContent),
  ).toEqual(["Operating account", "Reserve account"]);
  expect(
    within(select("Month"))
      .getAllByRole("option")
      .map((option) => option.textContent),
  ).toEqual(["January 2025", "February 2025", "March 2025"]);
  // The values are the ones they had.
  expect(
    within(select("Month"))
      .getAllByRole("option")
      .map((option) => option.getAttribute("value")),
  ).toEqual(["2025-01", "2025-02", "2025-03"]);

  await userEvent.selectOptions(select("Account"), "Reserve account");
  await vi.waitFor(() => expect(select("Account").value).toBe(RESERVE_ID));
  expect(await screen.findByText("In balance")).toBeTruthy();
  // The month stays as it was.
  expect(select("Month").value).toBe("2025-02");

  await userEvent.selectOptions(select("Month"), "2025-03");
  expect(await screen.findByText("Open")).toBeTruthy();
  expect(select("Account").value).toBe(RESERVE_ID);
  expect(
    seen().filter((request) => request.includes("reconciliation")),
  ).toEqual([
    `GET /api/bank-accounts/${OPERATING_ID}/reconciliation?period=2025-02`,
    `GET /api/bank-accounts/${RESERVE_ID}/reconciliation?period=2025-02`,
    `GET /api/bank-accounts/${RESERVE_ID}/reconciliation?period=2025-03`,
  ]);
});

// ?account= and ?period= pick the account and the month when the
// association has them, and are ignored when it does not.
test("uses ?account= and ?period= only when they name one of the association's", async () => {
  const { seen } = stubPage(() => json(200, january()));
  const first = renderPage(`${PAGE}?account=${RESERVE_ID}&period=2025-01`);
  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(select("Account").value).toBe(RESERVE_ID);
  expect(select("Month").value).toBe("2025-01");
  first.unmount();

  renderPage(`${PAGE}?account=${ASSOCIATION_ID}&period=2031-07`);
  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(select("Account").value).toBe(OPERATING_ID);
  expect(select("Month").value).toBe("2025-02");
  expect(
    seen().filter((request) => request.includes("reconciliation")),
  ).toEqual([
    `GET /api/bank-accounts/${RESERVE_ID}/reconciliation?period=2025-01`,
    `GET /api/bank-accounts/${OPERATING_ID}/reconciliation?period=2025-02`,
  ]);
});

// While the requests are on their way the page says so, and a server error
// is shown as an error, never as an empty or balanced page.
test("shows a loading state, and the error state when a request fails", async () => {
  let answerAccounts: ((response: Response) => void) | undefined;
  stubFetch({
    [ACCOUNTS_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerAccounts = resolve;
      }),
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [OPERATING_ROUTE]: () => json(500, { detail: "figure too large" }),
  });
  renderPage();
  expect(screen.getByText("Loading the reconciliation…")).toBeTruthy();
  await vi.waitFor(() => expect(answerAccounts).toBeDefined());
  expect(screen.queryByRole("table")).toBeNull();
  answerAccounts?.(json(200, { items: ACCOUNTS }));

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load the reconciliation.");
  expect(screen.queryByText("In balance")).toBeNull();
  expect(screen.queryByText("No statement for this month.")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
});

// An association with no ledger gets a message, and no reconciliation is
// asked for.
test("says the association has no ledger when the bank accounts answer 404", async () => {
  const { seen } = stubFetch({
    [ACCOUNTS_ROUTE]: () => json(404, { detail: "not found" }),
    [PERIODS_ROUTE]: () => json(404, { detail: "not found" }),
  });
  renderPage();
  expect(
    await screen.findByText("This association has no ledger yet."),
  ).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByLabelText("Account")).toBeNull();
  expect(seen().some((request) => request.includes("reconciliation"))).toBe(
    false,
  );
});

// Each row of the associations page links to that association's bank page,
// after the trial balance and the bills, and the app routes the link to the
// page.
test("each association row links to its bank page, which the app shows at its route", async () => {
  // A row has one link to a page, its name. Reached by the header's link
  // from a bank page, the name leads to that association's bank page.
  stubFetch({
    "GET /api/work/associations": () =>
      json(200, {
        items: [
          associationRow({
            id: ASSOCIATION_ID,
            name: "Abbott Townhomes",
            kind: "townhome",
            unit_count: 84,
          }),
        ],
      }),
  });
  const list = renderAt("/associations?tab=bank", <Associations />);
  const row = (await screen.findByText("Abbott Townhomes")).closest("tr");
  expect(row).not.toBeNull();
  expect(
    within(row as HTMLElement)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["Abbott Townhomes", `/associations/${ASSOCIATION_ID}/bank`]]);
  list.unmount();

  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    [ACCOUNTS_ROUTE]: () => json(200, { items: ACCOUNTS }),
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [OPERATING_ROUTE]: () => json(200, january()),
  });
  renderAt(PAGE, <App />);
  expect(
    await screen.findByRole("heading", { name: "Bank reconciliation" }),
  ).toBeTruthy();
  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(screen.getByText(ADMIN.email)).toBeTruthy();
  // The page has no line of links: the tabs have the trial balance and the
  // bills, and the side navigation the associations. Its links are the two
  // of the month, to the months beside February, and no other.
  const main = screen.getByRole("main");
  expect(
    within(main)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Previous month", `${PAGE}?account=${OPERATING_ID}&period=2025-01`],
    ["Next month", `${PAGE}?account=${OPERATING_ID}&period=2025-03`],
  ]);
  expect(main.querySelector("p.page-links")).toBeNull();
  expect(main.querySelector("h2.association-name")).toBeNull();
});

// --- The accountant's layout (docs/specs/u6-money-pages.md) -------------------

/**
 * Takes a drawn page away and forgets what it asked, so that the next page
 * a test draws asks afresh and shows nothing of an earlier answer.
 */
function away(page: { unmount(): void }) {
  page.unmount();
  queryClient.clear();
}

/** The rows of a table's foot, as the texts of their cells. */
function footTexts(name: string): string[][] {
  const table = screen.getByRole("table", { name });
  return Array.from(table.querySelectorAll("tfoot tr")).map((row) =>
    Array.from(row.querySelectorAll("td")).map(
      (cell) => cell.textContent ?? "",
    ),
  );
}

/** The headings of a table's columns. */
function columns(name: string): (string | null)[] {
  return within(screen.getByRole("table", { name }))
    .getAllByRole("columnheader")
    .map((header) => header.textContent);
}

/** The card the sum stands in. */
function sumCard(): HTMLElement {
  const card = screen
    .getByRole("table", { name: "Reconciliation" })
    .closest(".table-card");
  expect(card).not.toBeNull();
  return card as HTMLElement;
}

/** An item of one of the two lists of the books. */
function item(day: string, memo: string, cents: number) {
  return { entry_date: day, memo, amount_cents: cents };
}

/** January of the file with nothing reconciled and nothing matched: both
 * owner payments are in transit and both checks outstanding, and the fee
 * is not in the books. An answer that holds the server's identity. */
function nothingMatched(): Reconciliation {
  const answer = january();
  answer.reconciliation = null;
  answer.ledger_balance_cents = 130500;
  answer.deposits_in_transit = {
    total_cents: 50000,
    items: [
      item("2025-01-10", "Payment received", 30000),
      item("2025-01-31", "Payment received", 20000),
    ],
  };
  answer.outstanding_payments = {
    total_cents: 19500,
    items: [item("2025-01-20", "Payment of invoice INV-0001", 19500)],
  };
  answer.difference_cents = 16000;
  for (const each of answer.statement?.lines ?? []) {
    each.matched = false;
  }
  return answer;
}

/** January of the file with nothing in transit and nothing outstanding,
 * and the books at the balance that leaves the difference given. */
function nothingWaiting(differenceCents = 0): Reconciliation {
  const answer = january();
  answer.deposits_in_transit = { total_cents: 0, items: [] };
  answer.outstanding_payments = { total_cents: 0, items: [] };
  answer.ledger_balance_cents = 116000 - differenceCents;
  answer.difference_cents = differenceCents;
  return answer;
}

// protects=U6-3: the reconciliation is a sum a person reads down: what the bank says, plus the deposits it has not seen, less the payments it has not seen, what that comes to, what the books say, and the difference, under its heading, its day in full and the currency; of the six figures five are the server's own and the sixth is three of them added;
// fails_when=a row is missing, out of order or worded otherwise, the deposits are taken away or the payments added, the adjusted bank balance is copied from the books, the difference is not the one sent, a zero of the sum is a dash or a negative has a minus sign, the day is as stored, the currency is missing, the table has another name, or a sum a browser cannot hold exactly is shown as money;
// no_claim=requests are stubbed; the page does not check that the rows add up to the difference the server sent: the browser test holds that for the world's two accounts.
test("the reconciliation is a sum that ends in the difference the server sent", async () => {
  // January of the file: reconciled, with nothing left over.
  stubPage(() => json(200, january()));
  const first = renderPage(`${PAGE}?period=2025-01`);
  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(summary()).toEqual([
    ["Statement closing balance", "1,160.00"],
    ["Plus deposits in transit", "200.00"],
    ["Less outstanding payments", "70.00"],
    ["Adjusted bank balance", "1,290.00"],
    ["Balance in the books", "1,290.00"],
    ["Difference", "0.00"],
  ]);
  // The sum stands in a card, under its one heading, of level 2, and its
  // two lines: the day in full and the currency, which is said once.
  expect(
    within(sumCard())
      .getAllByRole("heading")
      .map((heading) => [heading.tagName, heading.textContent]),
  ).toEqual([["H2", "Reconciliation"]]);
  expect(
    Array.from(sumCard().querySelectorAll(".sheet-head > *")).map(
      (line) => line.textContent,
    ),
  ).toEqual([
    "Reconciliation",
    "As of January 31, 2025",
    "Amounts in US dollars",
  ]);
  // Which rows are totals: the adjusted bank balance is a subtotal of the
  // table's body, with a single rule above its figure, and the difference
  // the final total, in the table's foot, with a double rule under it. The
  // style sheet draws both by these classes.
  expect(
    Array.from(
      screen
        .getByRole("table", { name: "Reconciliation" })
        .querySelectorAll("tr"),
    ).map((row) => [row.parentElement?.tagName, row.className]),
  ).toEqual([
    ["TBODY", ""],
    ["TBODY", ""],
    ["TBODY", ""],
    ["TBODY", "sheet-subtotal"],
    ["TBODY", ""],
    ["TFOOT", "sheet-total"],
  ]);
  expect(screen.getAllByText("Amounts in US dollars")).toHaveLength(1);
  expect(document.body.textContent).not.toMatch(/2025-01-31/);
  away(first);

  // Deposits in transit of 500.00 and outstanding payments of 195.00: the
  // adjusted bank balance is the closing balance plus the first less the
  // second, which the books' balance here is not, and the difference is
  // the one sent.
  stubPage(() => json(200, nothingMatched()));
  const second = renderPage(`${PAGE}?period=2025-01`);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Out of balance by 160.00",
  );
  expect(summary()).toEqual([
    ["Statement closing balance", "1,160.00"],
    ["Plus deposits in transit", "500.00"],
    ["Less outstanding payments", "195.00"],
    ["Adjusted bank balance", "1,465.00"],
    ["Balance in the books", "1,305.00"],
    ["Difference", "160.00"],
  ]);
  away(second);

  // A difference below zero stands in parentheses, and a figure of zero
  // is written out in the sum.
  const below = nothingWaiting(-150);
  below.reconciliation = null;
  stubPage(() => json(200, below));
  const third = renderPage(`${PAGE}?period=2025-01`);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Out of balance by 1.50",
  );
  expect(summary()).toEqual([
    ["Statement closing balance", "1,160.00"],
    ["Plus deposits in transit", "0.00"],
    ["Less outstanding payments", "0.00"],
    ["Adjusted bank balance", "1,160.00"],
    ["Balance in the books", "1,161.50"],
    ["Difference", "(1.50)"],
  ]);
  away(third);

  // Three amounts the server may each send, whose sum a browser cannot
  // hold exactly: the page says that it could not load the reconciliation,
  // and draws no table.
  const tooLarge = january();
  tooLarge.deposits_in_transit.total_cents = 9007199254740991;
  stubPage(() => json(200, tooLarge));
  renderPage(`${PAGE}?period=2025-01`);
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "Could not load the reconciliation. Try again",
  );
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByText("In balance")).toBeNull();
  expect(screen.queryByText("Reconciliation")).toBeNull();
});

// protects=U6-4: under the sum, inside its card, the page says whether the month is reconciled, with the day in words beside "Reconciled" and no day beside the two other states, and whether the sum comes to nothing, with the difference as an alert without its sign; and no file of the two pages builds a calendar object, so that no time zone of a browser can move a day;
// fails_when=the state or the verdict stands outside the sum's card or above the sum, the day is as stored or stands beside a state that has none, the difference is shown with a sign or in parentheses in the alert, the column heading "Date" is gone, or the source of Bank.tsx, Statements.tsx, statementSheets.tsx or MonthControl.tsx holds `new Date`, `Date.` or `Intl`;
// no_claim=requests are stubbed; the four files are read as text; the day is the UTC day of the time the server sent, as before.
test("the state and the verdict stand under the sum, inside its card", async () => {
  /** Whether a part stands inside the sum's card, after the sum. */
  const underTheSum = (part: HTMLElement) =>
    sumCard().contains(part) &&
    Boolean(
      screen
        .getByRole("table", { name: "Reconciliation" })
        .compareDocumentPosition(part) & Node.DOCUMENT_POSITION_FOLLOWING,
    );

  // Reconciled: the pill, and beside it the day in words.
  stubPage(() => json(200, january()));
  const first = renderPage(`${PAGE}?period=2025-01`);
  const verdict = await screen.findByText("In balance");
  const reconciled = screen.getByText("Reconciled");
  expect(underTheSum(reconciled)).toBe(true);
  expect(underTheSum(verdict)).toBe(true);
  expect(reconciled.nextElementSibling?.textContent).toBe("on Dec 1, 2026");
  expect(document.body.textContent).not.toMatch(/2026-12-01/);
  expect(screen.queryByRole("alert")).toBeNull();
  // The column heading "Date" stays.
  expect(columns("Statement")[0]).toBe("Date");
  away(first);

  // Needs reconciling again, and Not reconciled: no day.
  for (const text of ["Needs reconciling again", "Not reconciled"]) {
    const answer = january();
    if (text === "Not reconciled") {
      answer.reconciliation = null;
    } else if (answer.reconciliation) {
      answer.reconciliation.current = false;
    }
    stubPage(() => json(200, answer));
    const page = renderPage(`${PAGE}?period=2025-01`);
    expect(underTheSum(await screen.findByText(text)), text).toBe(true);
    expect(underTheSum(screen.getByText("In balance")), text).toBe(true);
    expect(screen.queryByText(/^on /), text).toBeNull();
    expect(screen.queryByText("Reconciled"), text).toBeNull();
    away(page);
  }

  // Out of balance: an alert under the sum, the difference without its
  // sign, whichever side is larger.
  for (const [difference, words] of [
    [16000, "Out of balance by 160.00"],
    [-150, "Out of balance by 1.50"],
  ] as const) {
    const answer = nothingWaiting(difference);
    answer.reconciliation = null;
    stubPage(() => json(200, answer));
    const page = renderPage(`${PAGE}?period=2025-01`);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(words);
    expect(underTheSum(alert), words).toBe(true);
    expect(screen.queryByText("In balance"), words).toBeNull();
    away(page);
  }

  // No file of the two pages builds a calendar object.
  for (const [name, source] of Object.entries({
    "Bank.tsx": bankSource,
    "Statements.tsx": statementsSource,
    "statementSheets.tsx": sheetsSource,
    "MonthControl.tsx": monthControlSource,
  })) {
    expect(source.length, name).toBeGreaterThan(500);
    expect(source, name).not.toMatch(/new Date|Date\.|Intl/);
  }
});

// protects=U6-5: what explains the sum comes before the statement, in three lists that are always there and always in one order: the deposits in transit, the outstanding payments and the bank's lines that are not matched, each with its count, its rows, the days an item has waited as of the month's last day, and its total;
// fails_when=a list is missing, stands after the statement or in another order, the sum does not come first, a count is wrong or says "1 items", an item's days are counted from another day than the month's last, a day is as stored, a total is not the server's or not the sum of the list's lines, a matched line stands among the lines not matched or an unmatched one is left out, or a list with nothing draws a table;
// no_claim=requests are stubbed; the days are counted to the month's last day, which the answer names, and never to today.
test("three lists explain the sum, before the statement, each with its count, its days and its total", async () => {
  stubPage(() => json(200, nothingMatched()));
  const first = renderPage(`${PAGE}?period=2025-01`);
  await screen.findByRole("alert");

  // The sum, then the three lists, then the statement.
  expect(
    screen
      .getAllByRole("heading")
      .map((heading) => [heading.tagName, heading.textContent]),
  ).toEqual([
    ["H1", "Bank reconciliation"],
    ["H2", "Reconciliation"],
    ["H3", "Deposits in transit"],
    ["H3", "Outstanding payments"],
    ["H3", "Bank lines not matched"],
    ["H3", "Statement"],
  ]);
  // Each table is named as its card is headed.
  expect(
    screen
      .getAllByRole("table")
      .map((table) => table.getAttribute("aria-label")),
  ).toEqual([
    "Reconciliation",
    "Deposits in transit",
    "Outstanding payments",
    "Bank lines not matched",
    "Statement",
  ]);
  // Every table of the page is a sheet, and none carries the class a
  // packet's tables are drawn by. Each ends in one row of totals, in its
  // foot, and the page's own section carries the page's class.
  for (const table of screen.getAllByRole("table")) {
    const name = table.getAttribute("aria-label") ?? "";
    expect(table.classList.contains("sheet"), name).toBe(true);
    expect(table.classList.contains("statement"), name).toBe(false);
    expect(
      Array.from(table.querySelectorAll("tfoot tr")).map(
        (row) => row.className,
      ),
      name,
    ).toEqual(["sheet-total"]);
  }
  expect(
    screen.getByRole("heading", { level: 1 }).parentElement?.className,
  ).toBe("bank-page");

  // Two items: the count, the rows with the day in words and the days to
  // the month's last day, which is 0 for an item of that day, and the
  // total the server sent.
  expect(
    within(cardOf("Deposits in transit")).getByText("2 items"),
  ).toBeTruthy();
  expect(columns("Deposits in transit")).toEqual([
    "Date",
    "Entry",
    "Days in transit",
    "Amount",
  ]);
  expect(rowTexts("Deposits in transit")).toEqual([
    ["Jan 10, 2025", "Payment received", "21", "300.00"],
    ["Jan 31, 2025", "Payment received", "0", "200.00"],
  ]);
  expect(footTexts("Deposits in transit")).toEqual([
    ["Total", "", "", "500.00"],
  ]);

  // One item.
  expect(
    within(cardOf("Outstanding payments")).getByText("1 item"),
  ).toBeTruthy();
  expect(
    within(cardOf("Outstanding payments")).queryByText(/items/),
  ).toBeNull();
  expect(columns("Outstanding payments")).toEqual([
    "Date",
    "Entry",
    "Days outstanding",
    "Amount",
  ]);
  expect(rowTexts("Outstanding payments")).toEqual([
    ["Jan 20, 2025", "Payment of invoice INV-0001", "11", "195.00"],
  ]);
  expect(footTexts("Outstanding payments")).toEqual([
    ["Total", "", "", "195.00"],
  ]);

  // Every line is unmatched: the third list holds exactly those lines, in
  // the bank's order, with the sum of what came in and of what went out.
  expect(
    within(cardOf("Bank lines not matched")).getByText("3 lines"),
  ).toBeTruthy();
  expect(columns("Bank lines not matched")).toEqual([
    "Date",
    "Kind",
    "Reference",
    "Description",
    "Money in",
    "Money out",
  ]);
  expect(rowTexts("Bank lines not matched")).toEqual([
    [
      "Jan 11, 2025",
      "Deposit",
      "DEP-check-2025-01-10",
      "deposit DEP-check-2025-01-10",
      "300.00",
      "",
    ],
    ["Jan 24, 2025", "Check", "1001", "check 1001", "", "125.00"],
    ["Jan 31, 2025", "Fee", "FEE-2025-01", "fee FEE-2025-01", "", "15.00"],
  ]);
  expect(footTexts("Bank lines not matched")).toEqual([
    ["Total", "", "", "", "300.00", "140.00"],
  ]);
  away(first);

  // One line of three is unmatched: it alone stands in the list, and a
  // matched line never does. Nothing of it came in: that sum is nothing,
  // a dash.
  const one = january();
  (one.statement?.lines ?? []).forEach((each, at) => {
    each.matched = at !== 1;
  });
  stubPage(() => json(200, one));
  const second = renderPage(`${PAGE}?period=2025-01`);
  await screen.findByText("In balance");
  expect(
    within(cardOf("Bank lines not matched")).getByText("1 line"),
  ).toBeTruthy();
  expect(rowTexts("Bank lines not matched")).toEqual([
    ["Jan 24, 2025", "Check", "1001", "check 1001", "", "125.00"],
  ]);
  expect(footTexts("Bank lines not matched")).toEqual([
    ["Total", "", "", "", "\u2013", "125.00"],
  ]);
  away(second);

  // Every line matched, and nothing in transit or outstanding: each list
  // says "None." in place of its count and its table.
  stubPage(() => json(200, nothingWaiting()));
  renderPage(`${PAGE}?period=2025-01`);
  await screen.findByText("In balance");
  for (const heading of [
    "Deposits in transit",
    "Outstanding payments",
    "Bank lines not matched",
  ]) {
    const card = cardOf(heading);
    expect(within(card).getByText("None."), heading).toBeTruthy();
    expect(within(card).queryByRole("table"), heading).toBeNull();
    expect(card.textContent, heading).toBe(`${heading}None.`);
  }
  expect(
    screen
      .getAllByRole("table")
      .map((table) => table.getAttribute("aria-label")),
  ).toEqual(["Reconciliation", "Statement"]);
});

// protects=U6-5: an item the server should never list, dated after the month's last day or on a day that is no day, has no count of days: its cell stays empty, and no cell of the class `number` of the page holds a minus sign;
// fails_when=such an item's days are written below zero, as "-1", or any figure's cell of the page holds a hyphen or a minus sign;
// no_claim=requests are stubbed; the server lists an item only when it is dated on or before the month's last day, so this answer is one it does not send.
test("an item dated after the month's last day has no days, and no figure has a minus sign", async () => {
  const answer = january();
  answer.deposits_in_transit = {
    total_cents: 20000,
    items: [
      item("2025-02-01", "Payment received", 15000),
      item("soon", "Payment received", 5000),
    ],
  };
  stubPage(() => json(200, answer));
  renderPage(`${PAGE}?period=2025-01`);
  await screen.findByText("In balance");

  expect(rowTexts("Deposits in transit")).toEqual([
    ["Feb 1, 2025", "Payment received", "", "150.00"],
    ["soon", "Payment received", "", "50.00"],
  ]);
  expect(rowTexts("Outstanding payments")).toEqual([
    ["Jan 30, 2025", "Payment of invoice INV-0002", "1", "70.00"],
  ]);
  // The cells of the days are of the class `number`, and no such cell of
  // the page holds a hyphen or a minus sign.
  const days = Array.from(
    screen
      .getByRole("table", { name: "Deposits in transit" })
      .querySelectorAll("tbody td:nth-child(3)"),
  );
  expect(days.map((cell) => cell.className)).toEqual(["number", "number"]);
  const figures = Array.from(document.querySelectorAll("td.number"));
  expect(figures.length).toBeGreaterThan(20);
  for (const cell of figures) {
    expect(cell.textContent).not.toMatch(/[-\u2212]/);
  }
});

// protects=U6-6: the statement is listed whole, in the bank's order, with a day in words, its lines counted in the close desk's words and no column that says "Yes" on every line; its last row adds what came in and what went out;
// fails_when=the column "Matched" is back or a cell reads "Yes" or "No", a line is missing or out of the bank's order, a day is as stored, "Matched" counts every line or "Not matched" none, the two totals are exchanged or a line is left out of one, a sum of zero is an empty cell, or the cell of the other kind of a line holds a dash;
// no_claim=requests are stubbed; an unmatched line is not marked in this table: it stands in its own list.
test("the statement lists every line, counts them and adds them up", async () => {
  // All three lines matched.
  stubPage(() => json(200, january()));
  const first = renderPage(`${PAGE}?period=2025-01`);
  await screen.findByText("In balance");
  expect(columns("Statement")).toEqual([
    "Date",
    "Kind",
    "Reference",
    "Description",
    "Money in",
    "Money out",
  ]);
  expect(screen.queryByRole("columnheader", { name: "Matched" })).toBeNull();
  for (const cell of screen.getAllByRole("cell")) {
    expect(cell.textContent).not.toMatch(/^(Yes|No)$/);
  }
  expect(rowTexts("Statement")).toEqual([
    [
      "Jan 11, 2025",
      "Deposit",
      "DEP-check-2025-01-10",
      "deposit DEP-check-2025-01-10",
      "300.00",
      "",
    ],
    ["Jan 24, 2025", "Check", "1001", "check 1001", "", "125.00"],
    ["Jan 31, 2025", "Fee", "FEE-2025-01", "fee FEE-2025-01", "", "15.00"],
  ]);
  expect(footTexts("Statement")).toEqual([
    ["Total", "", "", "", "300.00", "140.00"],
  ]);
  expect(lineCounts()).toEqual([
    ["Lines of the statement", "3"],
    ["Matched", "3"],
    ["Not matched", "0"],
  ]);
  // The table is named by a label and has no caption: the word stands
  // once, as the heading of its card.
  expect(document.querySelector("caption")).toBeNull();
  expect(screen.getAllByText("Statement")).toHaveLength(1);
  away(first);

  // None matched: every line is still listed here, in the bank's order.
  stubPage(() => json(200, nothingMatched()));
  const second = renderPage(`${PAGE}?period=2025-01`);
  await screen.findByRole("alert");
  expect(lineCounts()).toEqual([
    ["Lines of the statement", "3"],
    ["Matched", "0"],
    ["Not matched", "3"],
  ]);
  expect(rowTexts("Statement").map((row) => row[0])).toEqual([
    "Jan 11, 2025",
    "Jan 24, 2025",
    "Jan 31, 2025",
  ]);
  away(second);

  // One of three matched.
  const one = january();
  (one.statement?.lines ?? []).forEach((each, at) => {
    each.matched = at === 2;
  });
  stubPage(() => json(200, one));
  const third = renderPage(`${PAGE}?period=2025-01`);
  await screen.findByText("In balance");
  expect(lineCounts()).toEqual([
    ["Lines of the statement", "3"],
    ["Matched", "1"],
    ["Not matched", "2"],
  ]);
  expect(rowTexts("Statement")).toHaveLength(3);
  away(third);

  // A statement on which nothing came in: the sum of money in is nothing,
  // a dash, and the cell of the other kind of a line stays empty.
  const out = nothingWaiting();
  if (out.statement) {
    out.statement.lines = [line(1, "2025-01-24", "check", 12500, "1001", true)];
    out.statement.closing_balance_cents = 87500;
  }
  out.ledger_balance_cents = 87500;
  stubPage(() => json(200, out));
  renderPage(`${PAGE}?period=2025-01`);
  await screen.findByText("In balance");
  expect(rowTexts("Statement")).toEqual([
    ["Jan 24, 2025", "Check", "1001", "check 1001", "", "125.00"],
  ]);
  expect(footTexts("Statement")).toEqual([
    ["Total", "", "", "", "\u2013", "125.00"],
  ]);
});

// protects=U6-7: under the statement's table, inside its card, one line says that the statement adds up, with its opening balance, what came in, what went out and its closing balance, and where the three do not come to the closing balance the line is an alert that says what they come to: the page does not claim what it has not added up;
// fails_when=the line is missing, stands elsewhere or is an alert for a statement that adds up, a zero in it is a dash, the money out is added, the line says "is the closing balance" of a statement that is a cent off, or a line is drawn where there is no statement;
// no_claim=requests are stubbed; the ledger refuses a statement that does not add up when it is taken in, so the second form is for an answer the server should never send.
test("one line under the statement says that it adds up, or that it does not", async () => {
  stubPage(() => json(200, january()));
  const first = renderPage(`${PAGE}?period=2025-01`);
  const proof = await screen.findByText(
    "Opening balance 1,000.00, plus money in 300.00, less money out 140.00, is the closing balance 1,160.00.",
  );
  expect(cardOf("Statement").contains(proof)).toBe(true);
  expect(proof.tagName).toBe("P");
  expect(proof.previousElementSibling).toBe(
    screen.getByRole("table", { name: "Statement" }),
  );
  expect(proof.getAttribute("role")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  away(first);

  // A statement with no line: nothing came in and nothing went out.
  const empty = nothingWaiting();
  if (empty.statement) {
    empty.statement.lines = [];
    empty.statement.closing_balance_cents = 100000;
  }
  empty.ledger_balance_cents = 100000;
  stubPage(() => json(200, empty));
  const second = renderPage(`${PAGE}?period=2025-01`);
  expect(
    await screen.findByText(
      "Opening balance 1,000.00, plus money in 0.00, less money out 0.00, is the closing balance 1,000.00.",
    ),
  ).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  away(second);

  // January with a closing balance one cent higher than its lines give.
  // The books follow it, so that the sum still comes to nothing and the
  // line is the page's one alert.
  const off = january();
  if (off.statement) {
    off.statement.closing_balance_cents = 116001;
  }
  off.ledger_balance_cents = 129001;
  stubPage(() => json(200, off));
  const third = renderPage(`${PAGE}?period=2025-01`);
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "Opening balance 1,000.00, plus money in 300.00, less money out 140.00, is 1,160.00, not the closing balance 1,160.01.",
  );
  expect(cardOf("Statement").contains(alert)).toBe(true);
  expect(alert.previousElementSibling).toBe(
    screen.getByRole("table", { name: "Statement" }),
  );
  // No text of the page says that the three are the closing balance.
  expect(document.body.textContent).not.toMatch(/is the closing balance/);
  away(third);

  // With no statement there is no such line.
  const none = january();
  none.period = period("2025-03", false);
  none.statement = null;
  none.difference_cents = null;
  none.reconciliation = null;
  stubPage(() => json(200, none));
  renderPage(`${PAGE}?period=2025-03`);
  expect(await screen.findByText("No statement for this month.")).toBeTruthy();
  expect(document.body.textContent).not.toMatch(
    /Opening balance|closing balance/,
  );
});

/** The links of the page, as [words, address] pairs, in order. */
function links(): (string | null)[][] {
  return screen
    .queryAllByRole("link")
    .map((link) => [link.textContent, link.getAttribute("href")]);
}

// protects=U6-8: the month is chosen as the Trial balance chooses it: the field's choices in words with the values they had, and a link to the month before and to the month after, each the same page with that month and the account shown, written whole, also where the page was opened with no account in its address; and the page asks its three readings and no other;
// fails_when=a choice of the field is as stored or has another value, a link is missing between two months of the ledger or stands at its first or its last month, a link's address leaves the account or the month out, names another account or another month, or puts the month first, `?account=` or `?period=` is not read, or the page asks anything but the bank accounts, the periods and the reconciliation;
// no_claim=requests are stubbed; a link is followed in memory, by the router: the browser test follows one in a browser.
test("the month's links carry the account shown, and neither stands at its end of the ledger", async () => {
  const { seen } = stubPage((request) => {
    const body = january();
    const asked = new URL(request.url).searchParams.get("period") ?? "";
    body.period = period(asked, asked !== "2025-03");
    return json(200, body);
  });

  // Opened with no account and no month: February of the first account,
  // between its two links, each with that account in its address.
  const first = renderPage();
  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(select("Month").value).toBe("2025-02");
  expect(
    within(select("Month"))
      .getAllByRole("option")
      .map((option) => [option.textContent, option.getAttribute("value")]),
  ).toEqual([
    ["January 2025", "2025-01"],
    ["February 2025", "2025-02"],
    ["March 2025", "2025-03"],
  ]);
  expect(links()).toEqual([
    ["Previous month", `${PAGE}?account=${OPERATING_ID}&period=2025-01`],
    ["Next month", `${PAGE}?account=${OPERATING_ID}&period=2025-03`],
  ]);
  // The three readings of the page, and no other.
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/bank-accounts/${OPERATING_ID}/reconciliation?period=2025-02`,
  ]);

  // "Next month" leads to March, the ledger's last month: no link after
  // it, and the one before it leads back to February.
  await userEvent.click(screen.getByRole("link", { name: "Next month" }));
  expect(await screen.findByText("Open")).toBeTruthy();
  expect(select("Month").value).toBe("2025-03");
  expect(select("Account").value).toBe(OPERATING_ID);
  expect(links()).toEqual([
    ["Previous month", `${PAGE}?account=${OPERATING_ID}&period=2025-02`],
  ]);
  away(first);

  // The reserve account in January, the ledger's first month: no link
  // before it, and the one after it keeps the account.
  const second = renderPage(`${PAGE}?account=${RESERVE_ID}&period=2025-01`);
  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(select("Account").value).toBe(RESERVE_ID);
  expect(select("Month").value).toBe("2025-01");
  expect(links()).toEqual([
    ["Next month", `${PAGE}?account=${RESERVE_ID}&period=2025-02`],
  ]);
  away(second);
  expect(
    seen().filter((request) => request.includes("reconciliation")),
  ).toEqual([
    `GET /api/bank-accounts/${OPERATING_ID}/reconciliation?period=2025-02`,
    `GET /api/bank-accounts/${OPERATING_ID}/reconciliation?period=2025-03`,
    `GET /api/bank-accounts/${RESERVE_ID}/reconciliation?period=2025-01`,
  ]);
});

/**
 * The month's control of the page that is drawn, as it stands in its row
 * of fields: what comes before the field, the field, and what comes after
 * it, each with its element, its classes and its words.
 */
function monthControl() {
  const month = screen.getByLabelText("Month") as HTMLSelectElement;
  const label = month.closest("label");
  const described = (part: Element | null | undefined) =>
    part ? [part.tagName, part.className, part.textContent] : null;
  return {
    row: label?.parentElement?.className,
    before: described(label?.previousElementSibling),
    field: [
      label?.tagName,
      label?.firstChild?.textContent,
      month.tagName,
      month.className,
      Array.from(month.options).map((option) => [option.text, option.value]),
    ],
    after: described(label?.nextElementSibling),
  };
}

// protects=U6-8: the two money pages choose their month as the Trial balance does, though that page keeps its own copy of the control: on all three the same two links with the same words and classes stand before and after the same field, with the same choices in words, in a row of fields, and neither link at its end of the ledger;
// fails_when=on the Bank page or the Statements page a link of the month is worded otherwise than on the Trial balance, has another class, stands on the other side of the field or outside the row of fields, the field has another class, another label or other choices, or a link stands at the ledger's first or last month on one page and not on another;
// no_claim=requests are stubbed; each page is drawn alone, with the same three months; the links' addresses are each page's own and are held by each page's test.
test("the Trial balance, the Bank page and the Statements page choose a month the same way", async () => {
  const UNDER = `GET /api/associations/${ASSOCIATION_ID}`;
  const asked = (request: Request) =>
    new URL(request.url).searchParams.get("period") ?? "";
  stubFetch({
    [ACCOUNTS_ROUTE]: () => json(200, { items: ACCOUNTS }),
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [OPERATING_ROUTE]: (request) => {
      const body = january();
      body.period = period(asked(request), true);
      return json(200, body);
    },
    [`${UNDER}/trial-balance`]: (request) =>
      json(200, {
        association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
        period: period(asked(request), true),
        funds: [],
        closing_debit_cents: 0,
        closing_credit_cents: 0,
      }),
    [`${UNDER}/balance-sheet`]: (request) =>
      json(200, {
        association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
        period: period(asked(request), true),
        fiscal_year: { first_month: "2025-01", last_month: "2025-12" },
        funds: [],
      }),
  });
  const pages: [string, ReactNode][] = [
    ["trial-balance", <TrialBalance key="trial-balance" />],
    ["bank", <Bank key="bank" />],
    ["statements", <Statements key="statements" />],
  ];
  const drawn = async (name: string, element: ReactNode, month: string) => {
    const page = renderAt(
      `/associations/${ASSOCIATION_ID}/${name}?period=${month}`,
      <Routes>
        <Route
          path={`/associations/:associationId/${name}`}
          element={element}
        />
      </Routes>,
    );
    await screen.findByText("In balance");
    const control = monthControl();
    away(page);
    return control;
  };

  const choices = [
    ["January 2025", "2025-01"],
    ["February 2025", "2025-02"],
    ["March 2025", "2025-03"],
  ];
  const field = ["LABEL", "Month", "SELECT", "month-select", choices];
  const previous = ["A", "month-link", "Previous month"];
  const next = ["A", "month-link", "Next month"];
  // What follows the control is the month's state, on every page.
  const state = ["SPAN", "period-status pill green", "Closed"];
  for (const [name, element] of pages) {
    // Between two months of the ledger: a link on each side of the field.
    expect(await drawn(name, element, "2025-02"), name).toEqual({
      row: "filters",
      before: previous,
      field,
      after: next,
    });
    // At the ledger's last month there is no link after the field.
    expect(await drawn(name, element, "2025-03"), name).toEqual({
      row: "filters",
      before: previous,
      field,
      after: state,
    });
    // At its first month there is none before it. On the Bank page the
    // field of the account stands first in the row.
    const first = await drawn(name, element, "2025-01");
    expect(first.after, name).toEqual(next);
    expect(first.field, name).toEqual(field);
    expect(first.before?.[0] ?? null, name).toBe(
      name === "bank" ? "LABEL" : null,
    );
  }
});

// protects=U6-14: on the Bank page money is written in one way: no cell of a figure holds a minus sign or a dollar sign, and every cell under a column of amounts holds a figure or a dash, but for the two kinds of cell the layout leaves empty: the cell of the other kind of a line of the bank, and the days of the row of totals;
// fails_when=a figure's cell of the page holds a hyphen, a minus sign or a dollar sign, a zero is left as an empty cell under a column of amounts, or a cell holds anything but a figure, a dash or a count of days;
// no_claim=requests are stubbed; one answer, with a negative difference, a line of each direction, two unmatched lines that both went out, so that a total is nothing, and items in both lists; that the page names no other way of writing money is read from its source by money.test.ts.
test("no figure of the Bank page has a minus sign or a dollar sign, and none is left empty", async () => {
  const answer = nothingMatched();
  answer.ledger_balance_cents = 146650;
  answer.difference_cents = -150;
  // The deposit is matched: of the lines that are not, none came in.
  const deposit = answer.statement?.lines[0];
  if (deposit) {
    deposit.matched = true;
  }
  stubPage(() => json(200, answer));
  renderPage(`${PAGE}?period=2025-01`);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Out of balance by 1.50",
  );

  const FIGURE = /^(\u2013|\(?\d{1,3}(,\d{3})*\.\d{2}\)?)$/;
  const cells = Array.from(document.querySelectorAll("td.number"));
  // 6 of the sum, 3 and 2 of each row of the two lists and of their
  // totals, and 2 of each line and of each total of the two tables of
  // lines.
  expect(cells).toHaveLength(6 + 3 * 2 + 2 * 2 + 3 * 2 + 4 * 2);
  for (const cell of cells) {
    expect(cell.textContent).not.toMatch(/[-\u2212$]/);
  }
  // A figure in parentheses holds its closing parenthesis in an element of
  // its own, the last of the cell, which the style sheet hangs to the
  // right of the column's edge; no other cell holds such an element.
  for (const cell of cells) {
    const hung = Array.from(cell.querySelectorAll("span.hang"));
    if (cell.textContent?.endsWith(")")) {
      expect(hung.map((part) => part.textContent)).toEqual([")"]);
      expect(cell.lastChild).toBe(hung[0]);
    } else {
      expect(hung).toEqual([]);
    }
  }
  expect(document.querySelectorAll("td.number span.hang")).toHaveLength(1);
  // The sum: every figure written out, the difference in parentheses.
  expect(summary().map((row) => row[1])).toEqual([
    "1,160.00",
    "500.00",
    "195.00",
    "1,465.00",
    "1,466.50",
    "(1.50)",
  ]);
  // The two lists: a count of days and an amount in every row, and in the
  // row of totals no days and the total.
  for (const name of ["Deposits in transit", "Outstanding payments"]) {
    for (const row of rowTexts(name)) {
      expect(row[2], name).toMatch(/^\d+$/);
      expect(row[3], name).toMatch(FIGURE);
    }
    expect(footTexts(name)[0]?.[2], name).toBe("");
    expect(footTexts(name)[0]?.[3], name).toMatch(FIGURE);
  }
  // The two tables of lines: a line holds its amount under one of the two
  // columns and nothing under the other, and the totals hold both.
  for (const name of ["Bank lines not matched", "Statement"]) {
    for (const row of rowTexts(name)) {
      const [moneyIn = "", moneyOut = ""] = row.slice(4);
      expect(
        [moneyIn, moneyOut].filter((text) => text === ""),
        name,
      ).toHaveLength(1);
      expect(`${moneyIn}${moneyOut}`, name).toMatch(FIGURE);
    }
  }
  // The totals hold both sums: of the two lines that are not matched
  // nothing came in, which is a dash and no empty cell.
  expect(footTexts("Bank lines not matched")[0]?.slice(4)).toEqual([
    "\u2013",
    "140.00",
  ]);
  expect(footTexts("Statement")[0]?.slice(4)).toEqual(["300.00", "140.00"]);
});

import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import type { components } from "../api/schema";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { Associations } from "./Associations";
import { Bank } from "./Bank";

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

function period(label: string, closed: boolean): Period {
  return {
    label,
    first_day: `${label}-01`,
    last_day: `${label}-28`,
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

/** The summary as [label, figure] pairs, in the order shown. */
function summary(): string[][] {
  return screen
    .getAllByRole("term")
    .map((term) => [
      term.textContent ?? "",
      term.nextElementSibling?.textContent ?? "",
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

// A reconciled month shows the four figures of L7-9 and the state, "In
// balance", the statement's lines with whether each is matched, and what is
// in transit and outstanding under those two headings.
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
  expect(
    screen.getByRole("heading", { name: "Abbott Townhomes" }),
  ).toBeTruthy();
  expect(summary()).toEqual([
    ["Statement closing balance", "1,160.00"],
    ["Balance in the books", "1,290.00"],
    ["Deposits in transit", "200.00"],
    ["Outstanding payments", "70.00"],
  ]);
  // The fifth: reconciled, with the date.
  expect(screen.getByText("Reconciled")).toBeTruthy();
  expect(screen.getByText("on 2026-12-01")).toBeTruthy();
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
    "Matched",
  ]);
  expect(rowTexts("Statement")).toEqual([
    [
      "2025-01-11",
      "Deposit",
      "DEP-check-2025-01-10",
      "deposit DEP-check-2025-01-10",
      "300.00",
      "",
      "Yes",
    ],
    ["2025-01-24", "Check", "1001", "check 1001", "", "125.00", "Yes"],
    ["2025-01-31", "Fee", "FEE-2025-01", "fee FEE-2025-01", "", "15.00", "Yes"],
  ]);
  expect(
    screen
      .getAllByRole("heading", { level: 3 })
      .map((heading) => heading.textContent),
  ).toEqual(["Deposits in transit", "Outstanding payments"]);
  expect(rowTexts("Deposits in transit")).toEqual([
    ["2025-01-31", "Payment received", "200.00"],
  ]);
  expect(rowTexts("Outstanding payments")).toEqual([
    ["2025-01-30", "Payment of invoice INV-0002", "70.00"],
  ]);
  expect(screen.getAllByRole("table")).toHaveLength(3);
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
  expect(screen.queryByText(/^on 20/)).toBeNull();
  expect(screen.queryByText("Not reconciled")).toBeNull();
  // The figures still agree.
  expect(screen.getByText("In balance")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(summary()).toEqual([
    ["Statement closing balance", "1,160.00"],
    ["Balance in the books", "1,340.00"],
    ["Deposits in transit", "250.00"],
    ["Outstanding payments", "70.00"],
  ]);
  expect(rowTexts("Deposits in transit")).toEqual([
    ["2025-01-28", "Payment received", "50.00"],
    ["2025-01-31", "Payment received", "200.00"],
  ]);
});

// A month whose figures do not agree and that nobody has reconciled says so,
// with the difference as an alert, and never "In balance".
test("says Not reconciled and Out of balance by, as an alert, when the figures do not agree", async () => {
  const unmatched = january();
  unmatched.reconciliation = null;
  // The fee is not in the books yet, and nothing is matched.
  unmatched.ledger_balance_cents = 130500;
  unmatched.deposits_in_transit.total_cents = 50000;
  unmatched.outstanding_payments.total_cents = 19500;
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
  expect(rowTexts("Statement").map((row) => row[6])).toEqual([
    "No",
    "No",
    "No",
  ]);
  first.unmount();

  // The difference is shown as a positive amount whichever side is larger,
  // and a figure of zero is written out. Another month, so that nothing of
  // the first is shown again.
  const below = january();
  below.period = period("2025-02", true);
  below.reconciliation = null;
  below.difference_cents = -150;
  below.deposits_in_transit = { total_cents: 0, items: [] };
  below.outstanding_payments = { total_cents: 0, items: [] };
  stubPage(() => json(200, below));
  renderPage(`${PAGE}?period=2025-02`);

  expect((await screen.findByRole("alert")).textContent).toBe(
    "Out of balance by 1.50",
  );
  expect(summary().slice(2)).toEqual([
    ["Deposits in transit", "0.00"],
    ["Outstanding payments", "0.00"],
  ]);
  // Nothing in transit and nothing outstanding: the headings stay, with no
  // table under them.
  expect(screen.getAllByText("None.")).toHaveLength(2);
  expect(screen.getAllByRole("table")).toHaveLength(1);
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
  stubFetch({
    "GET /api/associations": () =>
      json(200, {
        items: [
          {
            id: ASSOCIATION_ID,
            name: "Abbott Townhomes",
            kind: "townhome",
            state: "TX",
            unit_count: 84,
          },
        ],
        next_cursor: null,
      }),
  });
  const list = renderAt("/associations", <Associations />);
  const row = (await screen.findByText("Abbott Townhomes")).closest("tr");
  expect(row).not.toBeNull();
  expect(
    within(row as HTMLElement)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Trial balance", `/associations/${ASSOCIATION_ID}/trial-balance`],
    ["Bills", `/associations/${ASSOCIATION_ID}/bills`],
    ["Bank", `/associations/${ASSOCIATION_ID}/bank`],
    ["Statements", `/associations/${ASSOCIATION_ID}/statements`],
    // Since M3 piece 2 the Ledger cell ends with the link to the packets.
    ["Packets", `/associations/${ASSOCIATION_ID}/board-packets`],
    // Since M3 piece 1 the row ends with the link to the owners page.
    ["Owners", `/associations/${ASSOCIATION_ID}/owners`],
    // Since M2 piece 1 the "Records" cell follows, with the documents page.
    ["Documents", `/associations/${ASSOCIATION_ID}/documents`],
  ]);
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
  expect(
    within(screen.getByRole("main"))
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Associations", "/associations"],
    ["Trial balance", `/associations/${ASSOCIATION_ID}/trial-balance`],
    ["Bills", `/associations/${ASSOCIATION_ID}/bills`],
  ]);
});

// The look changes how the screens are drawn and adds no word to them
// (docs/specs/d1-look-of-the-screens.md, D1-12). Each test here draws the
// app at a page's address and compares the whole text of `main` with text
// written out below, which is what the page said on the commit the branch
// was cut from, 63ea868: the tests were first run against that commit.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { App } from "./App";
import type { components } from "./api/schema";
import { Root } from "./Root";
import {
  ADMIN,
  associationRow,
  json,
  noContent,
  renderAt,
  stubFetch,
} from "./test/helpers";

type Period = components["schemas"]["PeriodOut"];
type TrialBalanceData = components["schemas"]["TrialBalanceOut"];
type Bill = components["schemas"]["BillOut"];
type Email = components["schemas"]["InvoiceEmailOut"];
type EmailDetail = components["schemas"]["InvoiceEmailDetailOut"];
type PortalMe = components["schemas"]["PortalMeOut"];
type PortalUnit = components["schemas"]["PortalUnitOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const OTHER_ID = "01960000-0000-7000-8000-0000000000a2";
const SESSION = {
  "GET /api/auth/csrf": () => noContent(),
  "GET /api/me": () => json(200, ADMIN),
};

/** The whole text of the page: what `main` holds, and nothing around it. */
function mainText(): string {
  return screen.getByRole("main").textContent ?? "";
}

beforeEach(() => {
  window.localStorage.clear();
});

// protects=the associations page says what it said before the look, word for word;
// fails_when=a word, a label or a count is added to, taken from or changed in the page;
// no_claim=requests are stubbed; the text around `main`, which the shell draws, is not compared here.
test("the associations page says what the association in view gives it", async () => {
  // The words are those docs/specs/u1-the-association-in-view.md gives the
  // list: with its rows, with a search that finds nothing, and reached by
  // the header's link.
  stubFetch({
    ...SESSION,
    "GET /api/work/associations": () =>
      json(200, {
        items: [
          associationRow({
            id: ASSOCIATION_ID,
            name: "Abbott Townhomes",
            kind: "townhome",
            state: "TX",
            unit_count: 84,
            waiting: 3,
            closed_through: "2025-02",
            open_from: "2025-03",
            operating_cash_cents: 14000000,
            reserve_cash_cents: 0,
          }),
          associationRow({
            id: OTHER_ID,
            name: "Baker Condominiums",
            kind: "condo",
            state: "FL",
            unit_count: 212,
            open_from: "2025-01",
          }),
          associationRow({
            id: "01960000-0000-7000-8000-0000000000a3",
            name: "Cedar Court",
            kind: "hoa",
            state: "AZ",
            unit_count: 12,
          }),
        ],
      }),
  });
  const page = renderAt("/associations", <App />);

  expect(await screen.findByText("Baker Condominiums")).toBeTruthy();
  const headings = [
    "Name",
    "Kind",
    "State",
    "Units",
    "Waiting",
    "Closed through",
    "Operating cash",
    "Reserve cash",
  ];
  const rows = [
    "Abbott Townhomes",
    "townhome",
    "TX",
    "84",
    "3",
    "February 2025",
    "140,000.00",
    "0.00",
    "Baker Condominiums",
    "condo",
    "FL",
    "212",
    "0",
    "No month closed",
    "Cedar Court",
    "hoa",
    "AZ",
    "12",
    "0",
    "No books yet",
  ];
  const note =
    "Operating cash and reserve cash are the balances at the end of the month the books are closed through.";
  expect(mainText()).toBe(
    ["Associations", "Search associations", ...headings, ...rows, note].join(
      "",
    ),
  );

  // With a search that finds nothing.
  await userEvent.type(screen.getByLabelText("Search associations"), "zzz");
  expect(mainText()).toBe(
    ["Associations", "Search associations", "No association matches."].join(""),
  );
  page.unmount();

  // Reached by the header's link from a page of an association.
  renderAt("/associations?tab=bank", <App />);
  expect(await screen.findByText("Baker Condominiums")).toBeTruthy();
  expect(mainText()).toBe(
    [
      "Associations",
      "Choose an association to open its Bank page.",
      "Search associations",
      ...headings,
      ...rows,
      note,
    ].join(""),
  );
});

function period(label: string, closed: boolean): Period {
  return {
    label,
    first_day: `${label}-01`,
    last_day: `${label}-28`,
    status: closed ? "closed" : "open",
    closed_at: closed ? "2026-12-01T17:03:11.482913Z" : null,
  };
}

const TRIAL_BALANCE: TrialBalanceData = {
  association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
  period: period("2025-02", true),
  funds: [
    {
      code: "operating",
      name: "Operating fund",
      accounts: [
        {
          code: "1000",
          name: "Operating cash",
          type: "asset",
          opening_debit_cents: 13000000,
          opening_credit_cents: 0,
          debit_cents: 1000000,
          credit_cents: 0,
          closing_debit_cents: 14000000,
          closing_credit_cents: 0,
        },
        {
          code: "3000",
          name: "Operating fund balance",
          type: "equity",
          opening_debit_cents: 0,
          opening_credit_cents: 13000000,
          debit_cents: 0,
          credit_cents: 1000000,
          closing_debit_cents: 0,
          closing_credit_cents: 14000000,
        },
      ],
      debit_cents: 1000000,
      credit_cents: 1000000,
      closing_debit_cents: 14000000,
      closing_credit_cents: 14000000,
    },
    {
      code: "reserve",
      name: "Reserve fund",
      accounts: [
        {
          code: "1500",
          name: "Reserve cash",
          type: "asset",
          opening_debit_cents: 0,
          opening_credit_cents: 0,
          debit_cents: 100000000,
          credit_cents: 0,
          closing_debit_cents: 100000000,
          closing_credit_cents: 0,
        },
        {
          code: "3500",
          name: "Replacement fund balance",
          type: "equity",
          opening_debit_cents: 0,
          opening_credit_cents: 0,
          debit_cents: 0,
          credit_cents: 100000000,
          closing_debit_cents: 0,
          closing_credit_cents: 100000000,
        },
      ],
      debit_cents: 100000000,
      credit_cents: 100000000,
      closing_debit_cents: 100000000,
      closing_credit_cents: 100000000,
    },
  ],
  closing_debit_cents: 114000000,
  closing_credit_cents: 114000000,
};

// protects=the trial balance page says what it said before the look, word for word;
// fails_when=a word, a label or a count is added to, taken from or changed in the page;
// no_claim=requests are stubbed; the tabs above `main` are the shell's and are not compared here.
test("the trial balance page says what it said before the look", async () => {
  stubFetch({
    ...SESSION,
    [`GET /api/associations/${ASSOCIATION_ID}/periods`]: () =>
      json(200, {
        items: [
          period("2025-01", true),
          period("2025-02", true),
          period("2025-03", false),
        ],
      }),
    [`GET /api/associations/${ASSOCIATION_ID}/trial-balance`]: () =>
      json(200, TRIAL_BALANCE),
  });
  renderAt(`/associations/${ASSOCIATION_ID}/trial-balance`, <App />);

  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(mainText()).toBe(
    [
      "Trial balance",
      "Associations",
      "Abbott Townhomes",
      "Month",
      "2025-01",
      "2025-02",
      "2025-03",
      "Closed",
      "Operating fund",
      "Code",
      "Account",
      "Opening",
      "Debits",
      "Credits",
      "Closing debit",
      "Closing credit",
      "1000",
      "Operating cash",
      "130,000.00 Dr",
      "10,000.00",
      "140,000.00",
      "3000",
      "Operating fund balance",
      "130,000.00 Cr",
      "10,000.00",
      "140,000.00",
      "Total",
      "10,000.00",
      "10,000.00",
      "140,000.00",
      "140,000.00",
      "Reserve fund",
      "Code",
      "Account",
      "Opening",
      "Debits",
      "Credits",
      "Closing debit",
      "Closing credit",
      "1500",
      "Reserve cash",
      "1,000,000.00",
      "1,000,000.00",
      "3500",
      "Replacement fund balance",
      "1,000,000.00",
      "1,000,000.00",
      "Total",
      "1,000,000.00",
      "1,000,000.00",
      "1,000,000.00",
      "1,000,000.00",
      "In balance",
    ].join(""),
  );
});

function bill(number: number, status: Bill["status"]): Bill {
  return {
    id: `01960000-0000-7000-8000-0000000000b${number}`,
    vendor: {
      id: "01960000-0000-7000-8000-0000000000c1",
      name: "Evergreen Landscaping",
    },
    invoice_number: `LS-2025-00${number}`,
    invoice_date: "2025-01-20",
    description: "January mowing",
    amount_cents: 1250000,
    fund: number === 3 ? "reserve" : "operating",
    status,
    approval:
      status === "open"
        ? null
        : {
            approved_on: "2025-02-01",
            by: {
              type: "staff",
              id: "01960000-0000-7000-8000-000000000002",
              email: "manager2@alder.example.com",
            },
          },
    payment:
      status === "paid"
        ? {
            paid_date: "2025-02-05",
            method: "check",
            check_number: 1001,
            reference: null,
            by: { type: "system", id: null, email: null },
          }
        : null,
  };
}

// protects=the bills page says what it said before the look, word for word, with a row's form open;
// fails_when=a word, a label or a count is added to, taken from or changed in the page;
// no_claim=requests are stubbed; one form of one row is opened, not every one.
test("the bills page says what it said before the look", async () => {
  stubFetch({
    ...SESSION,
    [`GET /api/associations/${ASSOCIATION_ID}/bills`]: () =>
      json(200, {
        items: [bill(1, "open"), bill(2, "approved"), bill(3, "paid")],
        next_cursor: "after-three",
      }),
  });
  renderAt(`/associations/${ASSOCIATION_ID}/bills`, <App />);

  expect(await screen.findByText("LS-2025-003")).toBeTruthy();
  const head = [
    "Bills",
    "Associations · Trial balance",
    "Status",
    "All",
    "Open",
    "Approved",
    "Paid",
    "Invoice date",
    "Vendor",
    "Invoice number",
    "Description",
    "Fund",
    "Amount",
    "Status",
    "Action",
  ];
  const second = [
    "2025-01-20",
    "Evergreen Landscaping",
    "LS-2025-002",
    "January mowing",
    "Operating",
    "12,500.00",
    "Approved",
    "Pay",
  ];
  const third = [
    "2025-01-20",
    "Evergreen Landscaping",
    "LS-2025-003",
    "January mowing",
    "Reserve",
    "12,500.00",
    "Paid",
  ];
  const first = [
    "2025-01-20",
    "Evergreen Landscaping",
    "LS-2025-001",
    "January mowing",
    "Operating",
    "12,500.00",
    "Open",
  ];
  expect(mainText()).toBe(
    [...head, ...first, "Approve", ...second, ...third, "Load more"].join(""),
  );

  // With the first row's form open.
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  expect(mainText()).toBe(
    [
      ...head,
      ...first,
      "Approved on",
      "Record approval",
      "Cancel",
      ...second,
      ...third,
      "Load more",
    ].join(""),
  );
});

const FROM = "Greenway Lawn Care <greenway-billing@example.com>";
const BODY =
  "Bill to: Abbott Townhomes\nInvoice number: GW-1002\n\nMowing of the common areas\n\nAmount due: $1,250.00";

function email(number: number, status: Email["status"]): Email {
  return {
    id: `01960000-0000-7000-8000-0000000000e${number}`,
    received_date: "2025-03-10",
    from_address: FROM,
    subject: `Invoice GW-100${number}`,
    status,
  };
}

const EMAILS = [
  email(1, "new"),
  email(2, "proposed"),
  email(3, "needs_person"),
  email(4, "approved"),
  email(5, "rejected"),
];

const PROPOSED: EmailDetail = {
  ...email(2, "proposed"),
  body: BODY,
  coding: {
    outcome: "proposed",
    reason: null,
    model: "stand-in",
    coded_at: "2026-11-26T12:00:00.000000Z",
    proposal: {
      id: "01960000-0000-7000-8000-0000000000f2",
      status: "pending",
      proposed_by: {
        agent_id: "01960000-0000-7000-8000-0000000000a9",
        name: "Invoice agent",
      },
      association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
      vendor: {
        id: "01960000-0000-7000-8000-0000000000c1",
        name: "Greenway Lawn Care",
      },
      account: { code: "6100", name: "Landscaping" },
      fund: { code: "operating", name: "Operating fund" },
      invoice_number: "GW-1002",
      invoice_date: "2025-03-10",
      amount_cents: 125000,
      description: "Mowing of the common areas",
    },
  },
};

const HANDED: EmailDetail = {
  ...email(3, "needs_person"),
  body: "Please pay.",
  coding: {
    outcome: "needs_person",
    reason: "no association is named",
    model: "stand-in",
    coded_at: "2026-11-26T12:00:00.000000Z",
    proposal: null,
  },
};

// protects=the invoice inbox says what it said before the look, word for word, with no email chosen, with a proposal open and with an email that needs a person open;
// fails_when=a word, a label or a count is added to, taken from or changed in the page;
// no_claim=requests are stubbed; the form that rejects a proposal is not opened.
test("the invoice inbox says what it said before the look", async () => {
  stubFetch({
    ...SESSION,
    "GET /api/invoice-emails": () =>
      json(200, { items: EMAILS, next_cursor: "after-five" }),
    [`GET /api/invoice-emails/${PROPOSED.id}`]: () => json(200, PROPOSED),
    [`GET /api/invoice-emails/${HANDED.id}`]: () => json(200, HANDED),
  });
  renderAt("/invoices", <App />);

  expect(await screen.findByText("Invoice GW-1005")).toBeTruthy();
  const list = [
    "Invoice inbox",
    "Associations",
    "Status",
    "All",
    "New",
    "Proposed",
    "Needs a person",
    "Approved",
    "Rejected",
    "Received",
    "From",
    "Subject",
    "Status",
    "2025-03-10",
    FROM,
    "Invoice GW-1001",
    "New",
    "2025-03-10",
    FROM,
    "Invoice GW-1002",
    "Proposed",
    "2025-03-10",
    FROM,
    "Invoice GW-1003",
    "Needs a person",
    "2025-03-10",
    FROM,
    "Invoice GW-1004",
    "Approved",
    "2025-03-10",
    FROM,
    "Invoice GW-1005",
    "Rejected",
    "Load more",
  ];
  expect(mainText()).toBe(
    [...list, "Choose an email to see it here."].join(""),
  );

  // The proposal, with the agent's coding and the two buttons.
  await userEvent.click(
    screen.getByRole("button", { name: "Invoice GW-1002" }),
  );
  await screen.findByRole("heading", { name: "Invoice GW-1002" });
  expect(mainText()).toBe(
    [
      ...list,
      "Invoice GW-1002",
      "From",
      FROM,
      "Received",
      "2025-03-10",
      "Status",
      "Proposed",
      BODY,
      "Coding",
      "Association",
      "Abbott Townhomes",
      "Vendor",
      "Greenway Lawn Care",
      "Account",
      "6100 Landscaping (Operating fund)",
      "Invoice number",
      "GW-1002",
      "Invoice date",
      "2025-03-10",
      "Amount",
      "1,250.00",
      "Description",
      "Mowing of the common areas",
      "Proposed by",
      "Invoice agent",
      "Approve",
      "Reject",
    ].join(""),
  );

  // An email that needs a person.
  await userEvent.click(
    screen.getByRole("button", { name: "Invoice GW-1003" }),
  );
  await screen.findByRole("heading", { name: "Invoice GW-1003" });
  expect(mainText()).toBe(
    [
      ...list,
      "Invoice GW-1003",
      "From",
      FROM,
      "Received",
      "2025-03-10",
      "Status",
      "Needs a person",
      "Please pay.",
      "Coding",
      "Needs a person: no association is named",
    ].join(""),
  );
});

const OWNER: PortalMe = {
  person: {
    id: "01960000-0000-7000-8000-0000000000c1",
    full_name: "Casey Morgan",
  },
  email: "casey@example.com",
  company: {
    id: "01960000-0000-7000-8000-00000000000a",
    name: "Alder Management",
  },
};

function home(number: number, changes: Partial<PortalUnit>): PortalUnit {
  return {
    unit: {
      id: `01960000-0000-7000-8000-0000000000b${number}`,
      label: `10${number}`,
      street: `10${number} Alder Way`,
      city: "Springfield",
      postal_code: "00000",
    },
    association: { id: ASSOCIATION_ID, name: "Alder Association 1" },
    owned_since: "2025-01-01",
    has_ledger: true,
    balance_cents: 0,
    brought_forward_cents: 0,
    ...changes,
  };
}

// protects=the owner's home says what it said before the look, word for word, for a home that owes, one in credit, one that owes nothing and one with no account;
// fails_when=a word, a label or a figure is added to, taken from or changed in the page;
// no_claim=requests are stubbed; the header, which holds the company's and the owner's name, is outside `main` and is compared in the test of the header.
test("the owner's home says what it said before the look", async () => {
  vi.stubGlobal("location", {
    pathname: "/portal",
    assign: vi.fn(),
    origin: "https://homes.example.com",
  });
  const activityOf = (number: number) =>
    `GET /api/portal/units/01960000-0000-7000-8000-0000000000b${number}/activity`;
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/portal/me": () => json(200, OWNER),
    "GET /api/portal/units": () =>
      json(200, {
        as_of: "2025-02-28",
        items: [
          home(1, { balance_cents: 44700, brought_forward_cents: 10000 }),
          home(2, { balance_cents: -34700 }),
          home(3, {}),
          home(4, { has_ledger: false }),
        ],
      }),
    [activityOf(1)]: () =>
      json(200, {
        items: [
          {
            date: "2025-02-01",
            kind: "charge",
            description: "Assessment 2025-02",
            amount_cents: 34700,
          },
          {
            date: "2025-01-08",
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
        ],
        next_cursor: null,
      }),
    [activityOf(2)]: () =>
      json(200, {
        items: [
          {
            date: "2025-01-08",
            kind: "payment",
            description: "Payment by card",
            amount_cents: 34700,
          },
        ],
        next_cursor: "after-one",
      }),
    [activityOf(3)]: () => json(200, { items: [], next_cursor: null }),
  });
  renderAt("/portal", <Root />);

  await screen.findByRole("heading", { name: "104, 104 Alder Way" });
  await within(screen.getByRole("main")).findByText("Balance brought forward");
  await within(screen.getByRole("main")).findByText("Nothing yet.");
  await within(screen.getByRole("main")).findByText("Payment by card");
  const columns = ["Activity", "Date", "Description", "Charge", "Payment"];
  expect(mainText()).toBe(
    [
      "101, 101 Alder Way",
      "Alder Association 1",
      "You owe $447.00 as of 2025-02-28.",
      ...columns,
      "2025-02-01",
      "Assessment 2025-02",
      "347.00",
      "2025-01-08",
      "Payment by check",
      "347.00",
      "2025-01-01",
      "Assessment 2025-01",
      "347.00",
      "2025-01-01",
      "Balance brought forward",
      "100.00",
      "102, 102 Alder Way",
      "Alder Association 1",
      "You have a credit of $347.00 as of 2025-02-28.",
      ...columns,
      "2025-01-08",
      "Payment by card",
      "347.00",
      "Load more",
      "103, 103 Alder Way",
      "Alder Association 1",
      "Nothing is owed as of 2025-02-28.",
      ...columns,
      "Nothing yet.",
      "104, 104 Alder Way",
      "Alder Association 1",
      "No account has been opened for this home yet.",
      "To sign in again, use this address: https://homes.example.com/portal/signin/01960000-0000-7000-8000-00000000000a",
    ].join(""),
  );
});

// The look changes how the screens are drawn and adds no word to them
// (docs/specs/d1-look-of-the-screens.md, D1-12). Each test here draws the
// app at a page's address and compares the whole text of `main` with text
// written out below, which is what the page said on the commit the branch
// was cut from, 63ea868: the tests were first run against that commit.
import { fireEvent, screen, within } from "@testing-library/react";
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
      groups: [
        {
          type: "asset",
          debit_cents: 1000000,
          credit_cents: 0,
          closing_debit_cents: 14000000,
          closing_credit_cents: 0,
        },
        {
          type: "equity",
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
      groups: [
        {
          type: "asset",
          debit_cents: 100000000,
          credit_cents: 0,
          closing_debit_cents: 100000000,
          closing_credit_cents: 0,
        },
        {
          type: "equity",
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

// protects=the trial balance page says the words docs/specs/u2-bills-and-trial-balance.md gives it, and no other: its month in words between the links to the months beside it, its accounts in groups with their totals, and an account's entries under it when it is opened;
// fails_when=a word, a label or a count is added to, taken from or changed in the page, or the page holds a line of links again;
// no_claim=requests are stubbed; the tabs above `main` are the shell's and are not compared here; one account is opened, not every one.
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
    [`GET /api/associations/${ASSOCIATION_ID}/accounts/1500/entries`]: (
      request,
    ) =>
      new URL(request.url).searchParams.get("cursor") === null
        ? json(200, {
            items: [
              {
                id: "01960000-0000-7000-8000-0000000000e1",
                entry_date: "2025-02-01",
                memo: "Assessment 2025-02",
                unit_label: "101",
                vendor_name: null,
                debit_cents: 100000000,
                credit_cents: 0,
                posted_by: "system",
              },
            ],
            next_cursor: "after-one",
          })
        : json(500, { detail: "figure too large" }),
  });
  renderAt(`/associations/${ASSOCIATION_ID}/trial-balance`, <App />);

  expect(await screen.findByText("In balance")).toBeTruthy();
  // The association's name is not among the words: it stands in the header
  // above the tabs, outside `main`.
  const head = [
    "Trial balance",
    "Previous month",
    "Month",
    "January 2025",
    "February 2025",
    "March 2025",
    "Next month",
    "Closed",
    "Operating fund",
    "Code",
    "Account",
    "Opening",
    "Debits",
    "Credits",
    "Closing debit",
    "Closing credit",
    "Assets",
    "1000",
    "Operating cash",
    "130,000.00 Dr",
    "10,000.00",
    "140,000.00",
    "Total assets",
    "10,000.00",
    "140,000.00",
    "Fund balance",
    "3000",
    "Operating fund balance",
    "130,000.00 Cr",
    "10,000.00",
    "140,000.00",
    "Total fund balance",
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
    "Assets",
    "1500",
    "Reserve cash",
    "1,000,000.00",
    "1,000,000.00",
  ];
  const foot = [
    "Total assets",
    "1,000,000.00",
    "1,000,000.00",
    "Fund balance",
    "3500",
    "Replacement fund balance",
    "1,000,000.00",
    "1,000,000.00",
    "Total fund balance",
    "1,000,000.00",
    "1,000,000.00",
    "Total",
    "1,000,000.00",
    "1,000,000.00",
    "1,000,000.00",
    "1,000,000.00",
    "In balance",
  ];
  expect(mainText()).toBe([...head, ...foot].join(""));
  // Neither a line of links nor the link it held, and no line with the
  // association's name.
  const main = screen.getByRole("main");
  expect(main.querySelector("p.page-links")).toBeNull();
  expect(main.querySelector("h2.association-name")).toBeNull();
  expect(within(main).queryByRole("link", { name: "Associations" })).toBeNull();

  // With Reserve cash opened to its entries of the month.
  await userEvent.click(screen.getByRole("button", { name: "Reserve cash" }));
  await screen.findByRole("table", { name: "Entries of 1500 Reserve cash" });
  const entries = [
    "Day",
    "Entry",
    "Debit",
    "Credit",
    "Posted by",
    "Feb 1, 2025",
    "Assessment 2025-02 · Unit 101",
    "1,000,000.00",
    "system",
  ];
  expect(mainText()).toBe([...head, ...entries, "Load more", ...foot].join(""));
  // And when a further page of them cannot be read.
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  await within(main).findByRole("alert");
  expect(mainText()).toBe(
    [
      ...head,
      ...entries,
      "Could not load the entries. Try again",
      ...foot,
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
    account:
      number === 3
        ? { code: "7100", name: "Roofing" }
        : { code: "6100", name: "Landscaping" },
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

// protects=the bills page says the words docs/specs/u2-bills-and-trial-balance.md gives it, and no other: its three figures, its list with each bill's account and its day in words, and a confirmation that is open, to approve and to pay, before a day is chosen and with the balance shown;
// fails_when=a word, a label or a count is added to, taken from or changed in the page, or the page holds a line of links again;
// no_claim=requests are stubbed; a confirmation for one bill of each kind is opened, not one for several, and no run is sent.
test("the bills page says what it said before the look", async () => {
  stubFetch({
    ...SESSION,
    [`GET /api/associations/${ASSOCIATION_ID}/bills`]: () =>
      json(200, {
        items: [bill(1, "open"), bill(2, "approved"), bill(3, "paid")],
        next_cursor: "after-three",
      }),
    [`GET /api/associations/${ASSOCIATION_ID}/bills/summary`]: () =>
      json(200, {
        open: { count: 1, amount_cents: 1250000 },
        approved: { count: 1, amount_cents: 1250000 },
        waiting: { count: 2, amount_cents: 2500000 },
      }),
    [`GET /api/associations/${ASSOCIATION_ID}/cash`]: () =>
      json(200, {
        on: "2025-02-05",
        accounts: [
          {
            fund: { code: "operating", name: "Operating fund" },
            account: { code: "1000", name: "Operating cash" },
            bank_account: {
              id: "01960000-0000-7000-8000-0000000000f1",
              name: "Operating account",
            },
            balance_cents: 26403293,
            spare_cents: 1000000,
          },
          {
            fund: { code: "reserve", name: "Reserve fund" },
            account: { code: "1500", name: "Reserve cash" },
            bank_account: null,
            balance_cents: 78442494,
            spare_cents: 78442494,
          },
        ],
      }),
  });
  renderAt(`/associations/${ASSOCIATION_ID}/bills`, <App />);

  expect(await screen.findByText("LS-2025-003")).toBeTruthy();
  const top = [
    "Bills",
    "Unpaid",
    "25,000.00",
    "2 bills",
    "To approve",
    "12,500.00",
    "1 bill",
    "To pay",
    "12,500.00",
    "1 bill",
  ];
  const head = [
    "Status",
    "Unpaid",
    "To approve",
    "To pay",
    "Paid",
    "All",
    "Invoice date",
    "Vendor",
    "Invoice number",
    "Description",
    "Account",
    "Fund",
    "Amount",
    "Status",
    "Action",
  ];
  const second = [
    "Jan 20, 2025",
    "Evergreen Landscaping",
    "LS-2025-002",
    "January mowing",
    "6100 Landscaping",
    "Operating",
    "12,500.00",
    "To pay",
    "Pay",
  ];
  const third = [
    "Jan 20, 2025",
    "Evergreen Landscaping",
    "LS-2025-003",
    "January mowing",
    "7100 Roofing",
    "Reserve",
    "12,500.00",
    "Paid",
  ];
  const first = [
    "Jan 20, 2025",
    "Evergreen Landscaping",
    "LS-2025-001",
    "January mowing",
    "6100 Landscaping",
    "Operating",
    "12,500.00",
    "To approve",
    "Approve",
  ];
  expect(mainText()).toBe(
    [...top, ...head, ...first, ...second, ...third, "Load more"].join(""),
  );
  // Neither a line of links nor the links it held, and no line with the
  // association's name.
  const main = screen.getByRole("main");
  expect(main.querySelector("p.page-links")).toBeNull();
  expect(main.querySelector("h2.association-name")).toBeNull();
  expect(within(main).queryByRole("link", { name: "Associations" })).toBeNull();
  expect(
    within(main).queryByRole("link", { name: "Trial balance" }),
  ).toBeNull();

  // With the confirmation to approve the first bill open, in the place of
  // the filter and the list.
  const confirmed = [
    "Vendor",
    "Invoice number",
    "Account",
    "Fund",
    "Amount",
    "Evergreen Landscaping",
  ];
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  expect(mainText()).toBe(
    [
      ...top,
      "Approve 1 bill",
      "Approved on",
      ...confirmed,
      "LS-2025-001",
      "6100 Landscaping",
      "Operating",
      "12,500.00",
      "Total",
      "12,500.00",
      "Record approval",
      "Cancel",
    ].join(""),
  );
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(mainText()).toBe(
    [...top, ...head, ...first, ...second, ...third, "Load more"].join(""),
  );

  // With the confirmation to pay the second bill open: before a day is
  // chosen, and with what the cash account holds on the day.
  await userEvent.click(screen.getByRole("button", { name: "Pay" }));
  const paying = [
    ...top,
    "Pay 1 bill",
    "Paid on",
    "Method",
    "Check",
    "Bank transfer",
    "Check number",
    ...confirmed,
    "LS-2025-002",
    "6100 Landscaping",
    "Operating",
    "12,500.00",
    "Total",
    "12,500.00",
  ];
  expect(mainText()).toBe(
    [
      ...paying,
      "Choose the day of payment to see what the account holds.",
      "Record payment",
      "Cancel",
    ].join(""),
  );
  fireEvent.change(screen.getByLabelText("Paid on"), {
    target: { value: "2025-02-05" },
  });
  await within(main).findByText("Operating cash");
  expect(mainText()).toBe(
    [
      ...paying,
      "Operating cash",
      "Operating account",
      "Balance in the books on Feb 5, 2025",
      "264,032.93",
      "Available from that day on",
      "10,000.00",
      "To pay, 1 bill",
      "12,500.00",
      "Balance after",
      "251,532.93",
      "This account cannot cover 12,500.00 from Feb 5, 2025 on. The ledger refuses a payment it cannot cover.",
      "Record payment",
      "Cancel",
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
    "To decide",
    "Needs a person",
    "Approved",
    "Rejected",
    "Received",
    "From",
    "Subject",
    "Status",
    "Mar 10, 2025",
    FROM,
    "Invoice GW-1001",
    "New",
    "Mar 10, 2025",
    FROM,
    "Invoice GW-1002",
    "To decide",
    "Mar 10, 2025",
    FROM,
    "Invoice GW-1003",
    "Needs a person",
    "Mar 10, 2025",
    FROM,
    "Invoice GW-1004",
    "Approved",
    "Mar 10, 2025",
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
      "Mar 10, 2025",
      "Status",
      "To decide",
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
      "Mar 10, 2025",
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
      "Mar 10, 2025",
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

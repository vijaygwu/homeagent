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
import {
  balanceSheet,
  incomeStatement,
  payables,
  receivables,
} from "./test/statements";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file,
// so that a mark of what is overdue hangs on no day the tests run on.
vi.mock("./times", async (original) => ({
  ...(await original<typeof import("./times")>()),
  readersDay: () => "2026-12-15",
}));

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
    [
      "Associations",
      "Add an association",
      "Search associations",
      ...headings,
      ...rows,
      note,
    ].join(""),
  );

  // With a search that finds nothing.
  await userEvent.type(screen.getByLabelText("Search associations"), "zzz");
  expect(mainText()).toBe(
    [
      "Associations",
      "Add an association",
      "Search associations",
      "No association matches.",
    ].join(""),
  );
  page.unmount();

  // Reached by the header's link from a page of an association.
  renderAt("/associations?tab=bank", <App />);
  expect(await screen.findByText("Baker Condominiums")).toBeTruthy();
  expect(mainText()).toBe(
    [
      "Associations",
      "Add an association",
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
    // The button that takes the tables away as a file
    // (docs/specs/b1-the-boards-monthly-list.md), under the row of the
    // month.
    "Download CSV",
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
      // The second bill's vendor carries a mark, and the other two bills'
      // vendors are in good standing.
      standing: {
        state: number === 2 ? "no_tax_form" : "good",
        soon_days: 30,
      },
    },
    invoice_number: `LS-2025-00${number}`,
    invoice_date: "2025-01-20",
    // Thirty days after the invoice day, and nobody gave it: the default.
    due_date: "2025-02-19",
    due_stored: false,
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

// protects=the bills page says the words docs/specs/u2-bills-and-trial-balance.md gives it, those of docs/specs/v2-vendor-records.md for a bill whose vendor is not in good standing, and those of docs/specs/w1-when-it-is-due.md for when a bill is due, and no other: its four figures, the fourth what is overdue, its list with each bill's account, its day in words and under it its due day, its terms and, for a bill that waits past that day, the mark, the mark after the vendor's name in the row of the one bill that carries it, and a confirmation that is open, to approve and to pay, before a day is chosen and with the balance shown, the one to pay with the bill's due day, terms and mark under "Due", the vendor's mark and the line that the payment is not refused;
// fails_when=a word, a label or a count is added to, taken from or changed in the page, the page holds a line of links again, a bill whose vendor is in good standing gains a word, the mark or its line is missing, worded otherwise or stands elsewhere, a due day, its terms or the mark of a bill that waits is missing or stands in another place, a paid bill carries the mark, or the confirmation to approve gains a word;
// no_claim=requests are stubbed; a confirmation for one bill of each kind is opened, not one for several, and no run is sent. The reader's day is fixed in this file, 2026-12-15, and the marks of what is overdue are of that day.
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
        overdue: { count: 2, amount_cents: 2500000 },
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
    // The fourth figure: what is overdue on the reader's day.
    "Overdue",
    "25,000.00",
    "2 bills",
  ];
  const head = [
    "Status",
    "Unpaid",
    "To approve",
    "To pay",
    "Paid",
    "All",
    "Invoice date",
    // The heading's second line.
    " ",
    "Due",
    "Vendor",
    "Invoice number",
    "Description",
    "Account",
    "Fund",
    "Amount",
    "Status",
    "Action",
  ];
  // Under a bill's invoice day: its due day and its terms, which say that
  // the day is assumed, and for a bill that waits past it the mark.
  const due = ["Feb 19, 2025", "Net 30, the default"];
  const second = [
    "Jan 20, 2025",
    ...due,
    "Overdue",
    "Evergreen Landscaping",
    // The mark, after the vendor's name.
    " ",
    "No tax form on file",
    "LS-2025-002",
    "January mowing",
    "6100 Landscaping",
    "Operating",
    "12,500.00",
    "To pay",
    "Pay",
  ];
  // A paid bill: its two days and its terms, and no mark.
  const third = [
    "Jan 20, 2025",
    ...due,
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
    ...due,
    "Overdue",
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
    "Vendor",
    "Invoice number",
    // The column of the due day, after the invoice number: the
    // confirmation to approve, above, has none.
    "Due",
    "Account",
    "Fund",
    "Amount",
    "Evergreen Landscaping",
    // The mark, after the vendor's name.
    " ",
    "No tax form on file",
    "LS-2025-002",
    // Under "Due": the bill's day, its terms and its mark.
    ...due,
    "Overdue",
    "6100 Landscaping",
    "Operating",
    "12,500.00",
    // The total's row has an empty cell under "Due", which says nothing.
    "Total",
    "12,500.00",
    // The line after the table and before the cash.
    "1 bill here is for a vendor that is not in good standing. The payment is not refused.",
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
    association: null,
    vendor: null,
    amount_cents: null,
    to_check: false,
    reason: null,
    possible_duplicates: [],
  };
}

/** What an opened email holds of its row, and beside it its key, with
 * nothing a person did, no bill under the key and no possible duplicate
 * (docs/specs/i2-a-next-step-in-the-inbox.md). */
function opened(item: Email) {
  const { possible_duplicates: _, ...row } = item;
  return {
    ...row,
    bill_key: `invoice-inbox:bill:${item.id}`,
    handling: null,
    unlinked_bill: null,
    duplicate_details: [],
    to_check: false,
    check_state: null,
    check: null,
    mistake: null,
    can_report_mistake: false,
    books_differ: null,
  };
}

// What the list holds of an email whose coding names a proposal.
const CODED = {
  association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
  vendor: {
    id: "01960000-0000-7000-8000-0000000000c1",
    name: "Greenway Lawn Care",
  },
  amount_cents: 125000,
};

const EMAILS: Email[] = [
  email(1, "new"),
  { ...email(2, "proposed"), ...CODED },
  { ...email(3, "needs_person"), reason: "no association is named" },
  { ...email(4, "approved"), ...CODED },
  { ...email(5, "rejected"), ...CODED },
];

const PROPOSED: EmailDetail = {
  ...opened(email(2, "proposed")),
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
  ...opened(email(3, "needs_person")),
  body: "Please pay.",
  coding: {
    outcome: "needs_person",
    reason: "no association is named",
    model: "stand-in",
    coded_at: "2026-11-26T12:00:00.000000Z",
    proposal: null,
  },
};

// protects=the invoice inbox says what it said before the look, word for word, with no email chosen, with a proposal open and with an email that needs a person open, and since docs/specs/u5-rows-that-name-the-thing.md what that spec gives its rows: the headings "Association", "Vendor" and "Amount", a row's association, vendor and amount, and a reason under a subject; and since docs/specs/i2-a-next-step-in-the-inbox.md what that spec gives it: the two choices "Recorded by hand" and "Set aside" of Status, and under an email that needs a person the buttons "Record the bill by hand" and "Set aside"; and since docs/specs/m3-6-a-vendor-sends-an-invoice.md the two tabs "Email" and "From vendors" under the title;
// fails_when=a word, a label or a count is added to, taken from or changed in the page;
// no_claim=requests are stubbed; the form that rejects a proposal is not opened, and neither are the form that records a bill by hand and the form that sets an email aside, whose words web/src/pages/InvoiceInboxNextStep.test.tsx holds.
test("the invoice inbox says what it said before the look", async () => {
  stubFetch({
    ...SESSION,
    "GET /api/invoice-emails": () =>
      json(200, { items: EMAILS, next_cursor: "after-five" }),
    [`GET /api/invoice-emails/${PROPOSED.id}`]: () => json(200, PROPOSED),
    [`GET /api/invoice-emails/${HANDED.id}`]: () => json(200, HANDED),
  });
  // The answer holds an email of every state, so the page is drawn with
  // every email asked for.
  renderAt("/invoices?status=all", <App />);

  expect(await screen.findByText("Invoice GW-1005")).toBeTruthy();
  const list = [
    "Invoice inbox",
    // The two tabs (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
    "Email",
    "From vendors",
    "Status",
    "Not finished",
    "New",
    "To decide",
    "Needs a person",
    "Approved",
    "Rejected",
    "Recorded by hand",
    "Set aside",
    "All",
    "Received",
    "From",
    "Subject",
    "Association",
    "Vendor",
    "Amount",
    "Status",
    "Mar 10, 2025",
    FROM,
    "Invoice GW-1001",
    "New",
    "Mar 10, 2025",
    FROM,
    "Invoice GW-1002",
    "Abbott Townhomes",
    "Greenway Lawn Care",
    "1,250.00",
    "To decide",
    "Mar 10, 2025",
    FROM,
    "Invoice GW-1003",
    "no association is named",
    "Needs a person",
    "Mar 10, 2025",
    FROM,
    "Invoice GW-1004",
    "Abbott Townhomes",
    "Greenway Lawn Care",
    "1,250.00",
    "Approved",
    "Mar 10, 2025",
    FROM,
    "Invoice GW-1005",
    "Abbott Townhomes",
    "Greenway Lawn Care",
    "1,250.00",
    "Rejected",
    "Load more",
  ];
  // With no email in the address the list stands alone: no pane, and no
  // words in its place.
  expect(mainText()).toBe(list.join(""));
  expect(mainText()).not.toContain("Associations");
  expect(mainText()).not.toMatch(/Open|Waiting/);

  // The proposal, with the agent's coding and the two buttons. The pane
  // begins with "Close".
  await userEvent.click(screen.getByRole("link", { name: "Invoice GW-1002" }));
  await screen.findByRole("heading", { name: "Invoice GW-1002" });
  expect(mainText()).toBe(
    [
      ...list,
      "Close",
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
  await userEvent.click(screen.getByRole("link", { name: "Invoice GW-1003" }));
  await screen.findByRole("heading", { name: "Invoice GW-1003" });
  expect(mainText()).toBe(
    [
      ...list,
      "Close",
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
      // The next step, for the admin: the two buttons.
      "Record the bill by hand",
      "Set aside",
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

// protects=the owner's home says what docs/specs/m2-3-architectural-requests.md gives it (criteria 26 and 27), word for word, for a home that owes, one in credit, one that owes nothing and one with no account;
// fails_when=a word, a label or a figure is added to, taken from or changed in the page;
// no_claim=requests are stubbed; the header, which holds the company's and the owner's name, is outside `main` and is compared in the test of the header.
test("the owner's home says what its page is specified to say, word for word", async () => {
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

  await screen.findByRole("heading", { name: "104 Alder Way" });
  await within(screen.getByRole("main")).findByText("Balance brought forward");
  await within(screen.getByRole("main")).findByText("Nothing yet.");
  await within(screen.getByRole("main")).findByText("Payment by card");
  const columns = [
    "Activity Amounts in US dollars",
    "Date",
    "Description",
    "Charge",
    "Payment",
  ];
  const actions = [
    "Ask a question",
    "Your home, your account or the rules",
    "Ask to change the outside of your home",
    "A fence, a color, a roof, solar, planting",
    "Where the assessments go",
    "Your association's budget, line by line",
  ];
  expect(mainText()).toBe(
    [
      "101 Alder Way",
      "Home 101 · Alder Association 1",
      "You owe $447.00 as of Feb 28, 2025.",
      "This page takes no payments. Ask Alder Management how to pay.",
      "Last payment",
      "$347.00 Jan 8, 2025",
      "Last assessment",
      "$347.00 Feb 1, 2025",
      ...actions,
      ...columns,
      "Feb 1, 2025",
      "February 2025 assessment",
      "347.00",
      "Jan 8, 2025",
      "Payment by check",
      "347.00",
      "Jan 1, 2025",
      "January 2025 assessment",
      "347.00",
      "Jan 1, 2025",
      "Balance brought forward",
      "100.00",
      "102 Alder Way",
      "Home 102 · Alder Association 1",
      "You have a credit of $347.00 as of Feb 28, 2025.",
      "Last payment",
      "$347.00 Jan 8, 2025",
      ...actions,
      ...columns,
      "Jan 8, 2025",
      "Payment by card",
      "347.00",
      "Show earlier activity",
      "103 Alder Way",
      "Home 103 · Alder Association 1",
      "Nothing is owed as of Feb 28, 2025.",
      "Last payment",
      "None since Jan 1, 2025",
      "Last assessment",
      "None since Jan 1, 2025",
      ...actions,
      ...columns,
      "Nothing yet.",
      "104 Alder Way",
      "Home 104 · Alder Association 1",
      "No account has been opened for this home yet.",
      ...actions,
      "Bookmark your sign-in page",
      "You need it to sign in again: each management company has its own.",
    ].join(""),
  );
});

// --- The money pages (docs/specs/u6-money-pages.md, U6-16) --------------------

type Reconciliation = components["schemas"]["ReconciliationOut"];

const OPERATING_ACCOUNT_ID = "01960000-0000-7000-8000-0000000000b1";

// The three months of the two money pages: February, the latest closed
// month, stands between two others, so that both links of the month are
// drawn.
const MONTHS = {
  items: [
    period("2025-01", true),
    period("2025-02", true),
    period("2025-03", false),
  ],
};

// A reconciled February: the statement closes at 1,160.00 and adds up,
// 200.00 is in transit and 70.00 outstanding, and the books hold 1,290.00,
// so that the sum ends in a difference of nothing.
const RECONCILIATION: Reconciliation = {
  bank_account: { id: OPERATING_ACCOUNT_ID, name: "Operating account" },
  association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
  period: period("2025-02", true),
  statement: {
    opening_balance_cents: 100000,
    closing_balance_cents: 116000,
    lines: [
      {
        line_no: 1,
        posted_date: "2025-02-11",
        kind: "deposit",
        direction: "in",
        amount_cents: 30000,
        reference: "DEP-check-2025-02-10",
        description: "Deposit of check payments",
        matched: true,
      },
      {
        line_no: 2,
        posted_date: "2025-02-24",
        kind: "check",
        direction: "out",
        amount_cents: 12500,
        reference: "1001",
        description: "Check 1001",
        matched: true,
      },
      {
        line_no: 3,
        posted_date: "2025-02-28",
        kind: "fee",
        direction: "out",
        amount_cents: 1500,
        reference: "FEE-2025-02",
        description: "Monthly service fee",
        matched: true,
      },
    ],
  },
  ledger_balance_cents: 129000,
  deposits_in_transit: {
    total_cents: 20000,
    items: [
      {
        entry_date: "2025-02-28",
        memo: "Payment received",
        amount_cents: 20000,
      },
    ],
  },
  outstanding_payments: {
    total_cents: 7000,
    items: [
      {
        entry_date: "2025-02-27",
        memo: "Payment of invoice INV-0002",
        amount_cents: 7000,
      },
    ],
  },
  difference_cents: 0,
  reconciliation: {
    reconciled_at: "2026-12-01T17:03:11.482913Z",
    by: { type: "staff", id: ADMIN.id, email: ADMIN.email },
    current: true,
  },
  // Who checked (docs/specs/r1-who-checked-and-what-was-sent.md): the
  // admin, who is signed in, made that reconciliation, and nobody has
  // reviewed it.
  review: {
    reconciliation_id: "01960000-0000-7000-8000-0000000000c1",
    reconciled_by: { type: "staff", id: ADMIN.id, label: ADMIN.label },
    reviewed_at: null,
    reviewed_by: null,
    reviewer_payments: null,
  },
};

// protects=U6-16 and look rule 8: the Bank reconciliation page says the words docs/specs/u6-money-pages.md gives it, and no other: the month in words between its two links, the reconciliation as a sum under its heading, its day in full and the currency, the state and the verdict, the three lists that explain the sum, each with its count, its days and its total, and the statement with its counts, its totals and the line that it adds up;
// fails_when=a word, a label, a count or a figure is added to, taken from or changed in the page, a day or a month is written as stored, the column "Matched" or a "Yes" is back, a zero of the sum is a dash, or the association's name is written on the page;
// no_claim=requests are stubbed; the tabs and the header above `main` are the shell's and are not compared here; one reconciled month, with no line unmatched: the other states of the page are held by Bank.test.tsx.
test("the bank reconciliation page says what the money pages give it", async () => {
  stubFetch({
    ...SESSION,
    [`GET /api/associations/${ASSOCIATION_ID}/bank-accounts`]: () =>
      json(200, {
        items: [
          {
            id: OPERATING_ACCOUNT_ID,
            name: "Operating account",
            opened_on: "2025-01-01",
            account: { code: "1000", name: "Operating cash" },
            fund: { code: "operating", name: "Operating fund" },
          },
          {
            id: "01960000-0000-7000-8000-0000000000b2",
            name: "Reserve account",
            opened_on: "2025-01-01",
            account: { code: "1500", name: "Reserve cash" },
            fund: { code: "reserve", name: "Reserve fund" },
          },
        ],
      }),
    [`GET /api/associations/${ASSOCIATION_ID}/periods`]: () =>
      json(200, MONTHS),
    [`GET /api/bank-accounts/${OPERATING_ACCOUNT_ID}/reconciliation`]: () =>
      json(200, RECONCILIATION),
  });
  renderAt(`/associations/${ASSOCIATION_ID}/bank`, <App />);

  expect(await screen.findByText("In balance")).toBeTruthy();
  const lines = ["Date", "Kind", "Reference", "Description"];
  expect(mainText()).toBe(
    [
      "Bank reconciliation",
      // The row of the account and the month.
      "Account",
      "Operating account",
      "Reserve account",
      "Previous month",
      "Month",
      "January 2025",
      "February 2025",
      "March 2025",
      "Next month",
      "Closed",
      // The sum.
      "Reconciliation",
      "As of February 28, 2025",
      "Amounts in US dollars",
      "Statement closing balance",
      "1,160.00",
      "Plus deposits in transit",
      "200.00",
      "Less outstanding payments",
      "70.00",
      "Adjusted bank balance",
      "1,290.00",
      "Balance in the books",
      "1,290.00",
      "Difference",
      "0.00",
      "Reconciled",
      " ",
      "on Dec 1, 2026",
      " ",
      `by ${ADMIN.label}`,
      "In balance",
      "Not reviewed",
      "You reconciled this account. Another person records the review.",
      // What explains the sum.
      "Deposits in transit",
      "1 item",
      "Date",
      "Entry",
      "Days in transit",
      "Amount",
      "Feb 28, 2025",
      "Payment received",
      "0",
      "200.00",
      "Total",
      "200.00",
      "Outstanding payments",
      "1 item",
      "Date",
      "Entry",
      "Days outstanding",
      "Amount",
      "Feb 27, 2025",
      "Payment of invoice INV-0002",
      "1",
      "70.00",
      "Total",
      "70.00",
      "Bank lines not matched",
      "None.",
      // The statement.
      "Statement",
      "Lines of the statement",
      "3",
      "Matched",
      "3",
      "Not matched",
      "0",
      ...lines,
      "Money in",
      "Money out",
      "Feb 11, 2025",
      "Deposit",
      "DEP-check-2025-02-10",
      "Deposit of check payments",
      "300.00",
      "Feb 24, 2025",
      "Check",
      "1001",
      "Check 1001",
      "125.00",
      "Feb 28, 2025",
      "Fee",
      "FEE-2025-02",
      "Monthly service fee",
      "15.00",
      "Total",
      "300.00",
      "140.00",
      "Opening balance 1,000.00, plus money in 300.00, less money out 140.00, is the closing balance 1,160.00.",
    ].join(""),
  );
  // No line of links and no line with the name: the header above the tabs
  // names the association.
  const main = screen.getByRole("main");
  expect(main.querySelector("p.page-links, h2.association-name")).toBeNull();
  expect(main.textContent).not.toContain("Abbott Townhomes");
});

// protects=U6-16 and look rule 8: the Statements page says the words docs/specs/u6-money-pages.md gives it, and no other, on each of its four tabs: the six names as links, the month in words between its two links, each statement's heading with its lines in words and the currency, the balance sheet with its funds side by side, a total and the line that says what the total is, a negative in parentheses and a zero as a dash;
// fails_when=a word, a label, a count or a figure is added to, taken from or changed on one of the four tabs, the field "Statement" or the heading "Amount" is back, a day or a month is written as stored, a negative has a minus sign, a zero is an empty cell, "In balance" is said once for each fund, or the association's name is written on the page;
// no_claim=requests are stubbed; the tabs and the header above `main` are the shell's and are not compared here; a closed month with a budget, in balance: the other states of the page are held by Statements.test.tsx.
test("the statements page says what the money pages give it, on each of its four tabs", async () => {
  const under = `GET /api/associations/${ASSOCIATION_ID}`;
  stubFetch({
    ...SESSION,
    [`${under}/periods`]: () => json(200, MONTHS),
    [`${under}/balance-sheet`]: () => json(200, balanceSheet()),
    [`${under}/income-statement`]: () => json(200, incomeStatement()),
    [`${under}/receivables-aging`]: () => json(200, receivables()),
    [`${under}/payables-aging`]: () => json(200, payables()),
  });
  renderAt(`/associations/${ASSOCIATION_ID}/statements`, <App />);
  const tab = (name: string) =>
    within(
      within(screen.getByRole("main")).getByRole("navigation", {
        name: "Statement",
      }),
    ).getByRole("link", { name });

  // What stands above every statement: the title, the six tabs, of which
  // the last two are the reports of
  // docs/specs/b1-the-boards-monthly-list.md, the row of the month, and
  // the button that takes the table away as a file.
  const above = [
    "Statements",
    "Balance sheet",
    "Income statement",
    "Owners' balances by age",
    "Vendors' bills by age",
    "Check register",
    "General ledger",
    "Previous month",
    "Month",
    "January 2025",
    "February 2025",
    "March 2025",
    "Next month",
    "Closed",
    "Download CSV",
  ];
  const DASH = "\u2013";

  // The balance sheet.
  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(mainText()).toBe(
    [
      ...above,
      "Balance sheet",
      "As of February 28, 2025",
      "Amounts in US dollars",
      "Account",
      "Operating fund",
      "Reserve fund",
      "Total",
      "Assets",
      ...["Operating cash", "138,500.00", DASH, "138,500.00"],
      ...["Assessments receivable", "20,000.00", DASH, "20,000.00"],
      ...["Reserve cash", DASH, DASH, DASH],
      ...["Due from (to) operating fund", DASH, "12,000.00", "12,000.00"],
      ...["Total assets", "158,500.00", "12,000.00", "170,500.00"],
      "Liabilities",
      ...["Accounts payable", "5,200.00", DASH, "5,200.00"],
      ...["Prepaid assessments", DASH, DASH, DASH],
      ...["Due to (from) reserve fund", "12,000.00", DASH, "12,000.00"],
      ...["Accounts payable, reserve", DASH, "14,500.00", "14,500.00"],
      ...["Total liabilities", "17,200.00", "14,500.00", "31,700.00"],
      "Fund balance",
      ...["Operating fund balance", "100,000.00", DASH, "100,000.00"],
      ...["Replacement fund balance", DASH, DASH, DASH],
      ...["Results of earlier years", DASH, "1,000.00", "1,000.00"],
      ...["Net income, year to date", "41,300.00", "(3,500.00)", "37,800.00"],
      ...[
        "Fund balance, end of month",
        "141,300.00",
        "(2,500.00)",
        "138,800.00",
      ],
      ...[
        "Total liabilities and fund balance",
        "158,500.00",
        "12,000.00",
        "170,500.00",
      ],
      "Total adds the funds and sets off nothing between them: what one fund owes another stands among the assets and among the liabilities.",
      "In balance",
    ].join(""),
  );

  // The income statement.
  await userEvent.click(tab("Income statement"));
  await screen.findByRole("table", { name: "Operating fund" });
  const columns = [
    "Account",
    "Month",
    "Year to date",
    "Annual budget",
    "Actual",
    "Budget",
    "Difference",
    "Actual",
    "Budget",
    "Difference",
  ];
  const assessments = [
    "24,000.00",
    "25,000.00",
    "(1,000.00)",
    "48,000.00",
    "47,000.00",
    "1,000.00",
    "300,000.00",
  ];
  const reserve = [
    "6,000.00",
    "6,000.00",
    DASH,
    "12,000.00",
    "12,000.00",
    DASH,
    "72,000.00",
  ];
  expect(mainText()).toBe(
    [
      ...above,
      "Income statement",
      "For February 2025 and the fiscal year to date",
      "Fiscal year January 2025 to December 2025",
      "Against the budget adopted on Jan 1, 2025",
      "Amounts in US dollars",
      "Operating fund",
      ...columns,
      "Assessments",
      ...assessments,
      "Total revenue",
      ...assessments,
      "Landscaping",
      ...[
        DASH,
        "4,000.00",
        "(4,000.00)",
        "4,000.00",
        "8,000.00",
        "(4,000.00)",
        "48,000.00",
      ],
      "Pool",
      ...["(900.00)", DASH, "(900.00)", DASH, DASH, DASH, DASH],
      "Total expenses",
      ...[
        "(900.00)",
        "4,000.00",
        "(4,900.00)",
        "4,000.00",
        "8,000.00",
        "(4,000.00)",
        "48,000.00",
      ],
      "Net income",
      ...[
        "24,900.00",
        "21,000.00",
        "3,900.00",
        "44,000.00",
        "39,000.00",
        "5,000.00",
        "252,000.00",
      ],
      "Reserve fund",
      ...columns,
      "Reserve assessments",
      ...reserve,
      "Total revenue",
      ...reserve,
      "Total expenses",
      ...[DASH, DASH, DASH, DASH, DASH, DASH, DASH],
      "Net income",
      ...reserve,
    ].join(""),
  );

  // Owners' balances by age.
  await userEvent.click(tab("Owners' balances by age"));
  await screen.findByRole("table", { name: "Owners' balances by age" });
  const ages = [
    "0 to 30 days",
    "31 to 60 days",
    "61 to 90 days",
    "Over 90 days",
  ];
  expect(mainText()).toBe(
    [
      ...above,
      "Owners' balances by age",
      "As of February 28, 2025",
      "Amounts in US dollars",
      "Units that owe: 2. Units in credit: 1.",
      "Unit",
      ...ages,
      "Owed",
      "Credit",
      ...["101", "347.00", DASH, DASH, DASH, "347.00", DASH],
      ...["102", DASH, "100.00", "200.00", "300.00", "600.00", DASH],
      ...["103", DASH, DASH, DASH, DASH, DASH, "500.00"],
      ...["Total", "347.00", "100.00", "200.00", "300.00", "947.00", "500.00"],
      "Agrees with the books",
    ].join(""),
  );

  // Vendors' bills by age.
  await userEvent.click(tab("Vendors' bills by age"));
  await screen.findByText("Nothing is owed.");
  expect(mainText()).toBe(
    [
      ...above,
      "Vendors' bills by age",
      "As of February 28, 2025",
      "Amounts in US dollars",
      "Operating fund",
      "Vendor",
      ...ages,
      "Owed",
      ...["Acme Plumbing", "1,200.00", "4,000.00", DASH, DASH, "5,200.00"],
      ...["Total", "1,200.00", "4,000.00", DASH, DASH, "5,200.00"],
      "Agrees with the books",
      "Reserve fund",
      "Nothing is owed.",
      "Agrees with the books",
    ].join(""),
  );
  // No line of links and no line with the name, on any tab.
  const main = screen.getByRole("main");
  expect(main.querySelector("p.page-links, h2.association-name")).toBeNull();
  expect(main.textContent).not.toContain("Abbott Townhomes");
});

// protects=B1-17 and look rule 8: the two new tabs of the Statements page say the words docs/specs/b1-the-boards-monthly-list.md gives them, and no other: the six names as links, the month in words between its two links, the button's words, each report's heading with its month in words and the currency, the check register with each cash account's fund and bank account, its count with its noun, its seven columns and its total, and the general ledger with each account's code and name, its opening balance, its lines, its total and its closing balance;
// fails_when=a word, a label, a count or a figure is added to, taken from or changed on one of the two tabs, a day or a month is written as stored, a kind of entry is shown as stored, one payment is written in the plural, a balance has no side or a balance of nothing is not the dash alone, a negative has a minus sign, or the association's name is written on the page;
// no_claim=requests are stubbed; the tabs and the header above `main` are the shell's and are not compared here; a closed month, one register of two accounts and one ledger of two funds: the other states of the two tabs are held by ledgerSheets.test.tsx.
test("the two new tabs of the statements page say what the board's monthly list gives them", async () => {
  const under = `GET /api/associations/${ASSOCIATION_ID}`;
  const association = { id: ASSOCIATION_ID, name: "Abbott Townhomes" };
  const register: components["schemas"]["CheckRegisterOut"] = {
    association,
    period: period("2025-02", true),
    complete: true,
    max_lines: 10000,
    accounts: [
      {
        fund: { code: "operating", name: "Operating fund" },
        account: { code: "1000", name: "Operating cash" },
        bank_account: { id: OPERATING_ACCOUNT_ID, name: "Operating account" },
        count: 3,
        total_cents: 105874 + 2359600 + 2500,
        lines: [
          {
            id: "01960000-0000-7000-8000-0000000000d1",
            entry_date: "2025-02-10",
            kind: "vendor_payment",
            method: "check",
            check_number: 1017,
            reference: null,
            payee: {
              id: "01960000-0000-7000-8000-0000000000d2",
              name: "Gonzalez, King and Dodson",
            },
            invoice_number: "GKD-7",
            description: "Monthly grounds maintenance",
            memo: "Payment of invoice GKD-7",
            amount_cents: 105874,
          },
          {
            id: "01960000-0000-7000-8000-0000000000d3",
            entry_date: "2025-02-25",
            kind: "interfund_transfer",
            method: null,
            check_number: null,
            reference: null,
            payee: null,
            invoice_number: null,
            description: null,
            memo: "Transfer to reserve",
            amount_cents: 2359600,
          },
          {
            id: "01960000-0000-7000-8000-0000000000d4",
            entry_date: "2025-02-28",
            kind: "bank_item",
            method: null,
            check_number: null,
            reference: null,
            payee: null,
            invoice_number: null,
            description: null,
            memo: "Monthly service fee",
            amount_cents: 2500,
          },
        ],
      },
      {
        fund: { code: "reserve", name: "Reserve fund" },
        account: { code: "1500", name: "Reserve cash" },
        bank_account: null,
        count: 1,
        total_cents: 509241,
        lines: [
          {
            id: "01960000-0000-7000-8000-0000000000d5",
            entry_date: "2025-02-19",
            kind: "vendor_payment",
            method: "ach",
            check_number: null,
            reference: "ACH-000030",
            payee: {
              id: "01960000-0000-7000-8000-0000000000d6",
              name: "Brown, Phillips and Brown",
            },
            invoice_number: "BPB-2",
            description: "Seal coating of the parking lot",
            memo: "Payment of invoice BPB-2",
            amount_cents: 509241,
          },
        ],
      },
    ],
  };
  const ledger: components["schemas"]["GeneralLedgerOut"] = {
    association,
    period: period("2025-02", true),
    complete: true,
    max_lines: 10000,
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        debit_cents: 140574,
        credit_cents: 140574,
        accounts: [
          {
            code: "1000",
            name: "Operating cash",
            type: "asset",
            opening_debit_cents: 25307734,
            opening_credit_cents: 0,
            debit_cents: 34700,
            credit_cents: 105874,
            closing_debit_cents: 25236560,
            closing_credit_cents: 0,
            lines: [
              {
                id: "01960000-0000-7000-8000-0000000000d7",
                entry_date: "2025-02-03",
                memo: "Payment received",
                unit_label: null,
                vendor_name: null,
                debit_cents: 34700,
                credit_cents: 0,
                posted_by: "system",
              },
              {
                id: "01960000-0000-7000-8000-0000000000d8",
                entry_date: "2025-02-10",
                memo: "Payment of invoice GKD-7",
                unit_label: null,
                vendor_name: null,
                debit_cents: 0,
                credit_cents: 105874,
                posted_by: "accountant1@example.com",
              },
            ],
          },
          {
            code: "1200",
            name: "Assessments receivable",
            type: "asset",
            opening_debit_cents: 34700,
            opening_credit_cents: 0,
            debit_cents: 0,
            credit_cents: 34700,
            closing_debit_cents: 0,
            closing_credit_cents: 0,
            lines: [
              {
                id: "01960000-0000-7000-8000-0000000000d9",
                entry_date: "2025-02-03",
                memo: "Payment received",
                unit_label: "101",
                vendor_name: null,
                debit_cents: 0,
                credit_cents: 34700,
                posted_by: "system",
              },
            ],
          },
          {
            code: "2000",
            name: "Accounts payable",
            type: "liability",
            opening_debit_cents: 0,
            opening_credit_cents: 300000,
            debit_cents: 105874,
            credit_cents: 0,
            closing_debit_cents: 0,
            closing_credit_cents: 194126,
            lines: [
              {
                id: "01960000-0000-7000-8000-0000000000da",
                entry_date: "2025-02-10",
                memo: "Payment of invoice GKD-7",
                unit_label: null,
                vendor_name: "Gonzalez, King and Dodson",
                debit_cents: 105874,
                credit_cents: 0,
                posted_by: "accountant1@example.com",
              },
            ],
          },
        ],
      },
      {
        code: "reserve",
        name: "Reserve fund",
        debit_cents: 0,
        credit_cents: 0,
        accounts: [
          {
            code: "1500",
            name: "Reserve cash",
            type: "asset",
            opening_debit_cents: 0,
            opening_credit_cents: 0,
            debit_cents: 0,
            credit_cents: 0,
            closing_debit_cents: 0,
            closing_credit_cents: 0,
            lines: [],
          },
        ],
      },
    ],
  };
  stubFetch({
    ...SESSION,
    [`${under}/periods`]: () => json(200, MONTHS),
    [`${under}/check-register`]: () => json(200, register),
    [`${under}/general-ledger`]: () => json(200, ledger),
  });
  renderAt(
    `/associations/${ASSOCIATION_ID}/statements?view=check-register`,
    <App />,
  );

  // What stands above both reports: the title, the six tabs, the row of
  // the month and the button.
  const above = [
    "Statements",
    "Balance sheet",
    "Income statement",
    "Owners' balances by age",
    "Vendors' bills by age",
    "Check register",
    "General ledger",
    "Previous month",
    "Month",
    "January 2025",
    "February 2025",
    "March 2025",
    "Next month",
    "Closed",
    "Download CSV",
  ];
  const DASH = "–";

  // The check register.
  const main = await screen.findByRole("main");
  await within(main).findByRole("table", { name: "Operating cash" });
  const registerColumns = [
    "Day",
    "Paid by",
    "Number or reference",
    "Paid to",
    "Invoice",
    "For",
    "Amount",
  ];
  expect(mainText()).toBe(
    [
      ...above,
      "Check register",
      "For February 2025",
      "Amounts in US dollars",
      "Operating cash",
      "Operating fund · Operating account",
      "3 payments",
      ...registerColumns,
      ...[
        "Feb 10, 2025",
        "Check",
        "1017",
        "Gonzalez, King and Dodson",
        "GKD-7",
        "Monthly grounds maintenance",
        "1,058.74",
      ],
      ...["Feb 25, 2025", "Transfer between funds", "Transfer to reserve"],
      "23,596.00",
      ...["Feb 28, 2025", "Bank fee", "Monthly service fee", "25.00"],
      ...["Total", "24,679.74"],
      "Reserve cash",
      "Reserve fund",
      "1 payment",
      ...registerColumns,
      ...[
        "Feb 19, 2025",
        "Bank transfer",
        "ACH-000030",
        "Brown, Phillips and Brown",
        "BPB-2",
        "Seal coating of the parking lot",
        "5,092.41",
      ],
      ...["Total", "5,092.41"],
    ].join(""),
  );

  // The general ledger.
  await userEvent.click(
    within(
      within(main).getByRole("navigation", { name: "Statement" }),
    ).getByRole("link", { name: "General ledger" }),
  );
  await within(main).findByRole("table", { name: "Operating fund" });
  const ledgerColumns = [
    "Day",
    "Entry",
    "Posted by",
    "Debit",
    "Credit",
    "Balance",
  ];
  expect(mainText()).toBe(
    [
      ...above,
      "General ledger",
      "For February 2025",
      "Amounts in US dollars",
      "Operating fund",
      ...ledgerColumns,
      "1000 Operating cash",
      ...["Opening balance", "253,077.34 Dr"],
      ...["Feb 3, 2025", "Payment received", "system", "347.00"],
      ...["Feb 10, 2025", "Payment of invoice GKD-7"],
      ...["accountant1@example.com", "1,058.74"],
      ...["Total", "347.00", "1,058.74"],
      ...["Closing balance", "252,365.60 Dr"],
      "1200 Assessments receivable",
      ...["Opening balance", "347.00 Dr"],
      ...["Feb 3, 2025", "Payment received · Unit 101", "system", "347.00"],
      ...["Total", DASH, "347.00"],
      ...["Closing balance", DASH],
      "2000 Accounts payable",
      ...["Opening balance", "3,000.00 Cr"],
      "Feb 10, 2025",
      "Payment of invoice GKD-7 · Gonzalez, King and Dodson",
      ...["accountant1@example.com", "1,058.74"],
      ...["Total", "1,058.74", DASH],
      ...["Closing balance", "1,941.26 Cr"],
      ...["Total", "1,405.74", "1,405.74"],
      "Reserve fund",
      ...ledgerColumns,
      "1500 Reserve cash",
      ...["Opening balance", DASH],
      ...["Total", DASH, DASH],
      ...["Closing balance", DASH],
      ...["Total", DASH, DASH],
    ].join(""),
  );
  // No line of links and no line with the name, on either tab.
  expect(main.querySelector("p.page-links, h2.association-name")).toBeNull();
  expect(main.textContent).not.toContain("Abbott Townhomes");
});

// --- No link under a title that the side navigation has -------------------
// (docs/specs/u4-what-waits-first.md, U4-38)

type Entry = { name: string };
type FileSystem = {
  readFileSync(path: string, encoding: "utf8"): string;
  readdirSync(path: string, options: { withFileTypes: true }): Entry[];
};
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};

// protects=U4-38 and look rule 4: under its title a page has a line of links only where neither the tabs nor the side navigation has the link, or for a link back to the list the page is a part of: the line is written in six pages and in no other;
// fails_when=a seventh file of the pages or of the shell writes `page-links`, as when the line "Associations" is put back under the title of the Audit log, the Invoice inbox or the Lender questionnaires, or one of the six no longer writes it;
// no_claim=the sources are read as text: a class put together another way would not be seen. Which links each of the six holds is held by those pages' own tests.
test("a line of links under a title is written in six pages and in no other", () => {
  const files = node.process.getBuiltinModule("node:fs");
  const web = node.process.cwd();
  const sources = ["src/pages", "src/shell"].flatMap((folder) =>
    files
      .readdirSync(`${web}/${folder}`, { withFileTypes: true })
      .map((entry) => entry.name)
      .filter((name) => /\.tsx?$/.test(name) && !/\.test\./.test(name))
      .map((name) => `${folder}/${name}`),
  );
  // Every page and the shell are read.
  expect(sources.length).toBeGreaterThan(20);
  for (const name of [
    "pages/AuditLog.tsx",
    "pages/InvoiceInbox.tsx",
    "pages/Questionnaires.tsx",
    "shell/Shell.tsx",
  ]) {
    expect(sources).toContain(`src/${name}`);
  }
  const writers = sources
    .filter((path) =>
      /\bpage-links\b/.test(files.readFileSync(`${web}/${path}`, "utf8")),
    )
    .sort();
  expect(writers).toEqual([
    "src/pages/BoardPacket.tsx",
    "src/pages/BoardPackets.tsx",
    "src/pages/BoardReports.tsx",
    "src/pages/TrackRecord.tsx",
    "src/pages/Vendor.tsx",
    "src/pages/Work.tsx",
  ]);
  // The scan sees what it looks for: the line as a page writes it.
  expect(/\bpage-links\b/.test('<p className="page-links">')).toBe(true);
});

// One vendor's page (docs/specs/m3-3-vendor-page.md, VP-7), and the link
// that leads to it from the bills page of an association (VP-9). Requests
// are stubbed: a request the test does not list fails the test by itself.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { Vendor } from "./Vendor";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file.
vi.mock("../times", async (original) => ({
  ...(await original<typeof import("../times")>()),
  readersDay: () => "2026-12-15",
}));

type VendorDetail = components["schemas"]["VendorDetailOut"];
type Totals = components["schemas"]["VendorTotalsOut"];
type VendorBill = components["schemas"]["VendorBillOut"];
type AssociationBill = components["schemas"]["BillOut"];

const VENDOR_ID = "01960000-0000-7000-8000-0000000000e1";
const ABBOTT_ID = "01960000-0000-7000-8000-0000000000a1";
const BAKER_ID = "01960000-0000-7000-8000-0000000000a2";
const PAGE = `/vendors/${VENDOR_ID}`;
const DETAIL = `GET /api/vendors/${VENDOR_ID}`;
// The request as it is sent: with the day the page asks with.
const ASKED = `${DETAIL}?on=2026-12-15`;
const BILLS = `GET /api/vendors/${VENDOR_ID}/bills`;
// The card "Portal access" asks for itself once the vendor is drawn
// (docs/specs/m3-5-a-vendors-own-view.md). In this file its reading is
// listed and never answered: the card stays at its line of waiting, so
// that what these tests hold of the page's other cards, their buttons,
// their pills and their words, is not moved by it. The card's own tests,
// and the page's buttons with the card's reading answered, are in
// VendorPortalAccess.test.tsx.
const PORTAL = `GET /api/vendors/${VENDOR_ID}/portal`;
const portalWaits = () => new Promise<Response>(() => {});

const NO_BILL: Totals = {
  bill_count: 0,
  billed_cents: 0,
  paid_count: 0,
  paid_cents: 0,
  approved_count: 0,
  approved_cents: 0,
  open_count: 0,
  open_cents: 0,
  waiting_count: 0,
  waiting_cents: 0,
  days_to_pay: null,
};

// Seven bills in two associations: three paid, two approved and two open.
const EVERGREEN: VendorDetail = {
  id: VENDOR_ID,
  name: "Evergreen Landscaping",
  trade: "landscaping",
  email: "office@evergreen.example.com",
  phone: "555-0142",
  is_active: true,
  totals: {
    bill_count: 7,
    billed_cents: 1875000,
    paid_count: 3,
    paid_cents: 1250000,
    approved_count: 2,
    approved_cents: 500000,
    open_count: 2,
    open_cents: 125000,
    waiting_count: 4,
    waiting_cents: 625000,
    days_to_pay: 26,
  },
  by_association: [
    {
      association: { id: ABBOTT_ID, name: "Abbott Townhomes" },
      bill_count: 5,
      billed_cents: 1750000,
      paid_cents: 1250000,
      waiting_cents: 500000,
      days_to_pay: 26,
    },
    {
      // Nothing paid there yet: no days, and an empty cell for what is paid.
      association: { id: BAKER_ID, name: "Baker Condominiums" },
      bill_count: 2,
      billed_cents: 125000,
      paid_cents: 0,
      waiting_cents: 125000,
      days_to_pay: null,
    },
  ],
  by_month: [
    { month: "2025-03", billed_cents: 625000, paid_cents: 0 },
    { month: "2025-02", billed_cents: 0, paid_cents: 1250000 },
    { month: "2025-01", billed_cents: 1250000, paid_cents: 0 },
  ],
  // No standing in the answer, nothing on file and no year, but for what
  // a test gives.
  standing: null,
  tax_forms: [],
  insurance: [],
  licenses: [],
  by_year: [],
  requirement: null,
};

function bill(number: number, more: Partial<VendorBill> = {}): VendorBill {
  return {
    id: `01960000-0000-7000-8000-0000000000b${number}`,
    association: { id: ABBOTT_ID, name: "Abbott Townhomes" },
    invoice_number: `LS-2025-00${number}`,
    invoice_date: "2025-01-20",
    description: "January mowing",
    amount_cents: 1250000,
    fund: "operating",
    status: "open",
    approved_on: null,
    paid_date: null,
    ...more,
  };
}

const OPEN = bill(1, {
  association: { id: BAKER_ID, name: "Baker Condominiums" },
  invoice_date: "2025-03-12",
  description: "March mowing",
  amount_cents: 62500,
});
const APPROVED = bill(2, {
  invoice_date: "2025-03-10",
  description: "Tree removal",
  amount_cents: 250000,
  fund: "reserve",
  status: "approved",
  approved_on: "2025-03-11",
});
const PAID = bill(3, {
  status: "paid",
  approved_on: "2025-02-01",
  paid_date: "2025-02-15",
});

function billPage(items: VendorBill[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

/** The address the page is at, as the router holds it. */
function Address() {
  const location = useLocation();
  return (
    <output data-testid="address">
      {location.pathname}
      {location.search}
    </output>
  );
}

function address(): string {
  return screen.getByTestId("address").textContent ?? "";
}

function renderPage(path = PAGE) {
  return renderAt(
    path,
    <>
      <Routes>
        <Route path="/vendors/:vendorId" element={<Vendor />} />
      </Routes>
      <Address />
    </>,
  );
}

/** The one <h1> of the page. */
function title(): string {
  return screen.getByRole("heading", { level: 1 }).textContent ?? "";
}

/**
 * The four figures of the card, in order: the label, the figure, and the
 * small text under it.
 */
function figures(container: HTMLElement): (string | null)[][] {
  const card = container.querySelector("div.vendor-figures");
  expect(card).not.toBeNull();
  return Array.from(card?.querySelectorAll("dl > div") ?? []).map((group) =>
    Array.from(group.children).map((child) => child.textContent),
  );
}

function headersOf(table: HTMLElement): (string | null)[] {
  return within(table)
    .getAllByRole("columnheader")
    .map((header) => header.textContent);
}

function rowsOf(table: HTMLElement): string[][] {
  const [, ...bodyRows] = within(table).getAllByRole("row");
  return bodyRows.map((row) =>
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent ?? ""),
  );
}

// protects=a page that has no vendor to show keeps its heading "Vendor" and its link to the list, and says under them what is the matter: that it is loading, that it failed, with a way to try again, or that the vendor was not found;
// fails_when=one of the three says other words than the spec's, an answer of 404 or of 422 is shown as a failure, a failure is shown as "not found", the link to the list is missing, or "Try again" does not ask again;
// no_claim=answers are given by the test.
test("says that it is loading, that it failed, and that the vendor was not found", async () => {
  let answer: ((response: Response) => void) | undefined;
  stubFetch({
    [DETAIL]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  const loading = renderPage();
  expect(title()).toBe("Vendor");
  expect(screen.getByText("Loading vendor…")).toBeTruthy();
  const link = screen.getByRole("link", { name: "Vendors" });
  expect(link.getAttribute("href")).toBe("/vendors");
  expect(link.parentElement?.className).toBe("page-links");
  expect(screen.getByRole("heading", { level: 1 }).nextElementSibling).toBe(
    link.parentElement,
  );
  expect(screen.queryByRole("table")).toBeNull();
  await vi.waitFor(() => expect(answer).toBeDefined());
  loading.unmount();
  const { queryClient } = await import("../api/client");
  queryClient.clear();

  // Not found: a 404, and a 422 for an address that holds no id.
  for (const [path, status] of [
    [PAGE, 404],
    ["/vendors/not-an-id", 422],
  ] as const) {
    stubFetch({
      [DETAIL]: () => json(status, { detail: "not found" }),
      "GET /api/vendors/not-an-id": () => json(status, { detail: [] }),
    });
    const page = renderPage(path);
    expect(await screen.findByText("This vendor was not found.")).toBeTruthy();
    expect(title()).toBe("Vendor");
    expect(
      screen.getByRole("link", { name: "Vendors" }).getAttribute("href"),
    ).toBe("/vendors");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("table")).toBeNull();
    page.unmount();
    queryClient.clear();
  }

  // A failure, and "Try again".
  let calls = 0;
  const { seen } = stubFetch({
    [DETAIL]: () => {
      calls += 1;
      return calls === 1
        ? json(500, { detail: "figure too large" })
        : json(200, { ...EVERGREEN, totals: NO_BILL });
    },
    [PORTAL]: portalWaits,
  });
  renderPage();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the vendor. Try again");
  expect(alert.className).toBe("error");
  expect(title()).toBe("Vendor");
  expect(screen.getByRole("link", { name: "Vendors" })).toBeTruthy();
  expect(screen.queryByText("This vendor was not found.")).toBeNull();
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(
    await screen.findByRole("heading", {
      level: 1,
      name: "Evergreen Landscaping",
    }),
  ).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toEqual([ASKED, ASKED, PORTAL]);
});

// protects=a vendor's page is headed by its name, says its trade and how to reach it in one line, with the email and the phone only where it has them, and shows a vendor that is not active by the grey pill "Inactive" in an element of its own; "Active" is no longer written;
// fails_when=the heading is not the name, the line holds a word for a missing email or phone or a separator with nothing after it, the state is inside the line, an active vendor has a pill, or the pill of one that is not active is not grey;
// no_claim=three vendors, none with a bill and none with a standing in the answer, answered by the test; the standing in its place is held by the test of the standing below.
test.each([
  [
    "with an email and a phone",
    { email: "office@evergreen.example.com", phone: "555-0142" },
    "Landscaping · office@evergreen.example.com · 555-0142",
    true,
  ],
  [
    "with a phone alone",
    { email: null, phone: "555-0142" },
    "Landscaping · 555-0142",
    true,
  ],
  [
    "with neither, and not active",
    { email: null, phone: null },
    "Landscaping",
    false,
  ],
])(
  "the name, the line under it and the pill, %s",
  async (_, contact, line, active) => {
    stubFetch({
      [DETAIL]: () =>
        json(200, {
          ...EVERGREEN,
          ...contact,
          is_active: active,
          totals: NO_BILL,
          by_association: [],
          by_month: [],
        }),
      [PORTAL]: portalWaits,
    });
    const { container } = renderPage();

    const heading = await screen.findByRole("heading", {
      level: 1,
      name: "Evergreen Landscaping",
    });
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    // The link to the list, then the line, then the pill.
    const links = heading.nextElementSibling;
    expect(links?.className).toBe("page-links");
    expect(links?.textContent).toBe("Vendors");
    expect(
      within(links as HTMLElement)
        .getByRole("link")
        .getAttribute("href"),
    ).toBe("/vendors");
    const lineElement = links?.nextElementSibling;
    expect(lineElement?.tagName).toBe("P");
    expect(lineElement?.textContent).toBe(line);
    expect(lineElement?.children).toHaveLength(0);
    const pill = lineElement?.nextElementSibling;
    // No pill "Active": with no standing in the answer an active vendor
    // has nothing between its line and its figures.
    expect(screen.queryByText("Active")).toBeNull();
    if (active) {
      expect(pill?.className).toBe("vendor-figures");
    } else {
      // The grey pill for a vendor that is not active, alone in its line.
      expect(pill?.className).toBe("vendor-status");
      expect(pill?.textContent).toBe("Inactive");
      expect(pill?.children).toHaveLength(1);
      expect(pill?.firstElementChild?.className).toBe("pill grey");
      expect(pill?.nextElementSibling?.className).toBe("vendor-figures");
    }
    expect(container.querySelectorAll(".pill")).toHaveLength(active ? 0 : 1);
  },
);

// protects=the card of four figures says what the vendor was billed, what was paid, what waits and how many days payment takes, each with its small text, for a vendor with many bills, with one, with none paid and with none at all;
// fails_when=a figure or a small text differs from the spec's words, a zero amount is left empty in the card, "1 bill" or "average of 1 paid bill" is written in the plural, or a vendor with no paid bill is shown a number of days;
// no_claim=four sets of totals, answered by the test; the server works the figures out.
test.each([
  [
    "several paid and waiting bills",
    EVERGREEN.totals,
    [
      ["Billed", "18,750.00", "7 bills"],
      ["Paid", "12,500.00", "3 bills"],
      ["Unpaid", "6,250.00", "2 bills to approve, 2 bills to pay"],
      ["Days to pay", "26", "average of 3 paid bills"],
    ],
  ],
  [
    "exactly one bill, which is paid",
    {
      ...NO_BILL,
      bill_count: 1,
      billed_cents: 105874,
      paid_count: 1,
      paid_cents: 105874,
      days_to_pay: 0,
    },
    [
      ["Billed", "1,058.74", "1 bill"],
      ["Paid", "1,058.74", "1 bill"],
      ["Unpaid", "0.00", "0 bills to approve, 0 bills to pay"],
      ["Days to pay", "0", "average of 1 paid bill"],
    ],
  ],
  [
    "no paid bill",
    {
      ...NO_BILL,
      bill_count: 2,
      billed_cents: 231871,
      approved_count: 1,
      approved_cents: 200000,
      open_count: 1,
      open_cents: 31871,
      waiting_count: 2,
      waiting_cents: 231871,
    },
    [
      ["Billed", "2,318.71", "2 bills"],
      ["Paid", "0.00", "0 bills"],
      ["Unpaid", "2,318.71", "1 bill to approve, 1 bill to pay"],
      ["Days to pay", "—", "no paid bill yet"],
    ],
  ],
  [
    "no bill",
    NO_BILL,
    [
      ["Billed", "0.00", "0 bills"],
      ["Paid", "0.00", "0 bills"],
      ["Unpaid", "0.00", "0 bills to approve, 0 bills to pay"],
      ["Days to pay", "—", "no paid bill yet"],
    ],
  ],
])(
  "the four figures and their small text, for %s",
  async (_, totals, expected) => {
    const { seen } = stubFetch({
      [DETAIL]: () => json(200, { ...EVERGREEN, totals }),
      [PORTAL]: portalWaits,
      [BILLS]: () => json(200, billPage([PAID])),
    });
    const { container } = renderPage();
    await screen.findByRole("heading", { level: 1, name: EVERGREEN.name });

    expect(figures(container)).toEqual(expected);
    // The figure is the large one and the text under it the small one.
    const card = container.querySelector("div.vendor-figures");
    for (const group of card?.querySelectorAll("dl > div") ?? []) {
      expect(Array.from(group.children).map((child) => child.tagName)).toEqual([
        "DT",
        "DD",
        "DD",
      ]);
      expect(group.children[1]?.className).toBe("");
      expect(group.children[2]?.className).toBe("figure-note");
    }

    if (totals.bill_count === 0) {
      // A vendor with no bill: the card, and one line in place of the
      // three tables. Its bills are not asked for.
      expect(screen.getByText("No bills yet.")).toBeTruthy();
      expect(screen.queryByRole("table")).toBeNull();
      expect(screen.queryByLabelText("Status")).toBeNull();
      await new Promise((resolve) => setTimeout(resolve, 25));
      expect(seen()).toEqual([ASKED, PORTAL]);
    } else {
      expect(screen.queryByText("No bills yet.")).toBeNull();
      expect(await screen.findByRole("table", { name: "Bills" })).toBeTruthy();
      expect(screen.getAllByRole("table")).toHaveLength(3);
    }
  },
);

// protects=the three tables of a vendor's page have the spec's columns and words, each in a card that scrolls sideways: what each association was billed, with a link to its bills page, what was billed and paid each month, and the vendor's bills with their state and the days they were approved and paid;
// fails_when=a column, a word or a pill differs from the spec's, a table stands outside a `div.table-card`, an association's name does not link to its bills page, no days are shown as anything but a dash, or a bill with no approval or payment has something in that cell;
// no_claim=one vendor with three bills, answered by the test; how the tables look is judged from the photographs.
test("the three tables, their columns and their words", async () => {
  const { seen } = stubFetch({
    [DETAIL]: () => json(200, EVERGREEN),
    [PORTAL]: portalWaits,
    [BILLS]: () => json(200, billPage([OPEN, APPROVED, PAID])),
  });
  const { container } = renderPage();

  const byAssociation = await screen.findByRole("table", {
    name: "By association",
  });
  const byMonth = screen.getByRole("table", { name: "By month" });
  const bills = await screen.findByRole("table", { name: "Bills" });
  expect(screen.getAllByRole("table")).toEqual([byAssociation, byMonth, bills]);
  // Each stands in a card of its own.
  for (const table of [byAssociation, byMonth, bills]) {
    expect(table.parentElement?.tagName).toBe("DIV");
    expect(table.parentElement?.className).toBe("table-card");
  }
  // Seven cards: the four of what is on file and of the year's payments,
  // and the three of the bills.
  expect(container.querySelectorAll("div.table-card")).toHaveLength(7);

  expect(headersOf(byAssociation)).toEqual([
    "Association",
    "Bills",
    "Billed",
    "Paid",
    "Unpaid",
    "Days to pay",
  ]);
  expect(rowsOf(byAssociation)).toEqual([
    ["Abbott Townhomes", "5", "17,500.00", "12,500.00", "5,000.00", "26"],
    // A zero is an empty cell, and no days are a dash.
    ["Baker Condominiums", "2", "1,250.00", "", "1,250.00", "—"],
  ]);
  // An association's name links to its bills page.
  expect(
    within(byAssociation)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Abbott Townhomes", `/associations/${ABBOTT_ID}/bills`],
    ["Baker Condominiums", `/associations/${BAKER_ID}/bills`],
  ]);

  expect(headersOf(byMonth)).toEqual(["Month", "Billed", "Paid"]);
  expect(rowsOf(byMonth)).toEqual([
    ["March 2025", "6,250.00", ""],
    ["February 2025", "", "12,500.00"],
    ["January 2025", "12,500.00", ""],
  ]);
  expect(within(byMonth).queryByRole("link")).toBeNull();

  expect(headersOf(bills)).toEqual([
    "Invoice date",
    "Association",
    "Invoice number",
    "Description",
    "Fund",
    "Amount",
    "Status",
    "Approved",
    "Paid",
  ]);
  expect(rowsOf(bills)).toEqual([
    [
      "Mar 12, 2025",
      "Baker Condominiums",
      "LS-2025-001",
      "March mowing",
      "Operating",
      "625.00",
      "To approve",
      "",
      "",
    ],
    [
      "Mar 10, 2025",
      "Abbott Townhomes",
      "LS-2025-002",
      "Tree removal",
      "Reserve",
      "2,500.00",
      "To pay",
      "Mar 11, 2025",
      "",
    ],
    [
      "Jan 20, 2025",
      "Abbott Townhomes",
      "LS-2025-003",
      "January mowing",
      "Operating",
      "12,500.00",
      "Paid",
      "Feb 1, 2025",
      "Feb 15, 2025",
    ],
  ]);
  // A state is a pill and nothing else, as on the bills page: Open and
  // Approved blue, Paid green.
  const [, ...billRows] = within(bills).getAllByRole("row");
  const pills = billRows.map((row) => {
    const cell = within(row).getAllByRole("cell")[6];
    expect(cell?.children).toHaveLength(1);
    expect(cell?.firstElementChild?.tagName).toBe("SPAN");
    expect(cell?.firstElementChild?.textContent).toBe(cell?.textContent);
    return cell?.firstElementChild?.className;
  });
  expect(pills).toEqual(["pill amber", "pill amber", "pill green"]);

  // The filter stands at All, and nothing more is offered.
  const filter = screen.getByLabelText("Status") as HTMLSelectElement;
  expect(filter.value).toBe("");
  expect(
    Array.from(filter.options).map((option) => option.textContent),
  ).toEqual(["All", "To approve", "To pay", "Paid"]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(seen()).toEqual([ASKED, PORTAL, `${BILLS}?limit=50`]);
});

// protects=the filter of a vendor's bills is kept in the address and sent to the server, "Load more" asks for the next page with the cursor under the same filter, and a filter that finds none says so;
// fails_when=the filter is not in the address or not in the request, the cursor or the filter is lost at "Load more", the first page's rows are lost, an address with a filter is not asked for, or an empty answer shows a table;
// no_claim=answers are given by the test; the vendor is asked for once and not again at a change of the filter.
test("the filter is kept in the address, and Load more asks with the cursor and the status", async () => {
  const { seen } = stubFetch({
    [DETAIL]: () => json(200, EVERGREEN),
    [PORTAL]: portalWaits,
    [BILLS]: (request) => {
      const query = new URL(request.url).searchParams;
      if (query.get("status") === "approved") {
        return query.get("cursor") === "after-the-first"
          ? json(200, billPage([bill(5, { status: "approved" })]))
          : json(200, billPage([APPROVED], "after-the-first"));
      }
      if (query.get("status") === "open") {
        return json(200, billPage([]));
      }
      return json(200, billPage([OPEN, APPROVED, PAID]));
    },
  });
  renderPage();
  const table = () => screen.getByRole("table", { name: "Bills" });
  await screen.findByText("LS-2025-003");
  expect(address()).toBe(PAGE);

  const filter = () => screen.getByLabelText("Status") as HTMLSelectElement;
  await userEvent.selectOptions(filter(), "To pay");
  await vi.waitFor(() => expect(rowsOf(table())).toHaveLength(1));
  expect(address()).toBe(`${PAGE}?status=approved`);
  expect(filter().value).toBe("approved");
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  await screen.findByText("LS-2025-005");
  expect(rowsOf(table()).map((row) => row[2])).toEqual([
    "LS-2025-002",
    "LS-2025-005",
  ]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();

  // A filter that finds none: the card says so, and holds no table.
  await userEvent.selectOptions(filter(), "To approve");
  const none = await screen.findByText("No bills to show.");
  expect(none.parentElement?.className).toBe("table-card");
  expect(screen.queryByRole("table", { name: "Bills" })).toBeNull();
  expect(address()).toBe(`${PAGE}?status=open`);
  // The vendor stays shown, with its other two tables.
  expect(title()).toBe("Evergreen Landscaping");
  expect(screen.getAllByRole("table")).toHaveLength(2);

  // Back to All: the status leaves the address.
  await userEvent.selectOptions(filter(), "All");
  await screen.findByText("LS-2025-003");
  expect(address()).toBe(PAGE);

  // The vendor was asked for once. The bills were asked for at every
  // change of the filter and at "Load more": back at All they are shown
  // at once from what was read before, and are read again behind it.
  await vi.waitFor(() => expect(seen()).toHaveLength(7));
  expect(seen()).toEqual([
    ASKED,
    PORTAL,
    `${BILLS}?limit=50`,
    `${BILLS}?status=approved&limit=50`,
    `${BILLS}?status=approved&limit=50&cursor=after-the-first`,
    `${BILLS}?status=open&limit=50`,
    `${BILLS}?limit=50`,
  ]);
});

// protects=the table of bills asks apart from the vendor: while it loads and when it fails the vendor's name, figures and other tables stay shown, and the table's own place says "Loading bills…" or "Could not load the bills." with a way to try again; an address that holds a filter is asked for with it;
// fails_when=the whole page says loading or failed for the bills' sake, the words differ from the spec's, "Try again" does not ask again, or the filter of the address is not sent;
// no_claim=answers are given by the test.
test("the bills load and fail in their own place, while the vendor stays shown", async () => {
  let answer: ((response: Response) => void) | undefined;
  let calls = 0;
  const { seen } = stubFetch({
    [DETAIL]: () => json(200, EVERGREEN),
    [PORTAL]: portalWaits,
    [BILLS]: () => {
      calls += 1;
      if (calls === 1) {
        return new Promise<Response>((resolve) => {
          answer = resolve;
        });
      }
      return calls === 2 ? json(200, billPage([PAID])) : json(500, {});
    },
  });
  const { container } = renderPage(`${PAGE}?status=paid`);

  // The vendor is shown, and the bills are on their way.
  await screen.findByRole("heading", { level: 1, name: EVERGREEN.name });
  const loading = await screen.findByText("Loading bills…");
  expect(loading.parentElement?.className).toBe("table-card");
  expect(
    within(loading.parentElement as HTMLElement).getByRole("heading", {
      name: "Bills",
    }),
  ).toBeTruthy();
  expect(screen.queryByText("Loading vendor…")).toBeNull();
  expect(figures(container)[0]).toEqual(["Billed", "18,750.00", "7 bills"]);
  expect(screen.getByRole("table", { name: "By association" })).toBeTruthy();
  expect(screen.getByRole("table", { name: "By month" })).toBeTruthy();
  expect((screen.getByLabelText("Status") as HTMLSelectElement).value).toBe(
    "paid",
  );
  await vi.waitFor(() => expect(answer).toBeDefined());
  answer?.(json(500, { detail: "Server error" }));

  // The bills failed: the vendor stays, and the card says so.
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the bills. Try again");
  expect(alert.parentElement?.className).toBe("table-card");
  expect(title()).toBe("Evergreen Landscaping");
  expect(screen.queryByText("Could not load the vendor.")).toBeNull();
  expect(screen.getAllByRole("table")).toHaveLength(2);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(await screen.findByText("LS-2025-003")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toEqual([
    ASKED,
    PORTAL,
    `${BILLS}?status=paid&limit=50`,
    `${BILLS}?status=paid&limit=50`,
  ]);
});

// protects=nothing the server sends is set as HTML: a vendor's name, an association's name and a bill's description that hold markup are shown as the text they are;
// fails_when=a `<b>` in any of them becomes an element of the page;
// no_claim=one vendor and one bill; the server stores each as text and sends it as text.
test("a name and a description that hold markup are shown as text", async () => {
  const name = "Bold <b>Brothers</b> & Sons";
  const association = { id: ABBOTT_ID, name: "<b>Abbott</b> Townhomes" };
  stubFetch({
    [DETAIL]: () =>
      json(200, {
        ...EVERGREEN,
        name,
        by_association: [{ ...EVERGREEN.by_association[0], association }],
      }),
    [PORTAL]: portalWaits,
    [BILLS]: () =>
      json(
        200,
        billPage([bill(1, { association, description: "<b>Mowing</b>" })]),
      ),
  });
  const { container } = renderPage();

  expect(await screen.findByRole("heading", { level: 1, name })).toBeTruthy();
  expect(title()).toBe(name);
  expect(await screen.findByText("<b>Mowing</b>")).toBeTruthy();
  expect(screen.getByRole("link", { name: association.name })).toBeTruthy();
  expect(container.querySelector("b")).toBeNull();
});

function associationBill(number: number, vendorName: string): AssociationBill {
  return {
    id: `01960000-0000-7000-8000-0000000000b${number}`,
    vendor: {
      id: `01960000-0000-7000-8000-0000000000e${number}`,
      name: vendorName,
      standing: null,
    },
    invoice_number: `LS-2025-00${number}`,
    invoice_date: "2025-01-20",
    due_date: "2025-02-19",
    due_stored: false,
    description: "January mowing",
    amount_cents: 1250000,
    account: { code: "6100", name: "Landscaping" },
    fund: "operating",
    status: "paid",
    approval: {
      approved_on: "2025-02-01",
      by: { type: "system", id: null, email: null },
    },
    payment: {
      paid_date: "2025-02-05",
      method: "check",
      check_number: 1001,
      reference: null,
      by: { type: "system", id: null, email: null },
    },
  };
}

// protects=on the bills page of an association a bill's vendor is a link to that vendor's page, with the vendor's name as its words, and following it opens the page;
// fails_when=the vendor is plain text, the link holds another vendor's id or other words, the cell holds anything but the name, or the link leads somewhere that is not the vendor's page;
// no_claim=two bills of two vendors, answered by the test; that the bills page's whole text is as it was is held by look.test.tsx.
test("the bills page shows a bill's vendor as a link to the vendor's page", async () => {
  const first = associationBill(1, "Evergreen Landscaping");
  const second = associationBill(2, "Summit Roofing");
  const { seen } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    [`GET /api/associations/${ABBOTT_ID}/bills`]: () =>
      json(200, { items: [first, second], next_cursor: null }),
    // The bills page asks for its four figures beside its list.
    [`GET /api/associations/${ABBOTT_ID}/bills/summary`]: () =>
      json(200, {
        open: { count: 0, amount_cents: 0 },
        approved: { count: 0, amount_cents: 0 },
        waiting: { count: 0, amount_cents: 0 },
        overdue: { count: 0, amount_cents: 0 },
      }),
    [DETAIL]: () =>
      json(200, {
        ...EVERGREEN,
        totals: NO_BILL,
        by_association: [],
        by_month: [],
      }),
    [PORTAL]: portalWaits,
  });
  renderAt(`/associations/${ABBOTT_ID}/bills`, <App />);

  const main = await screen.findByRole("main");
  await within(main).findByText("LS-2025-001");
  const [, ...rows] = within(main).getAllByRole("row");
  // The vendor's cell is the third: a tick and the invoice date stand
  // before it.
  const vendorCells = rows.map((row) => within(row).getAllByRole("cell")[2]);
  // The vendor's cell holds the link and nothing else.
  for (const [index, item] of [first, second].entries()) {
    const cell = vendorCells[index] as HTMLElement;
    expect(cell.textContent).toBe(item.vendor.name);
    const links = within(cell).getAllByRole("link");
    expect(links).toHaveLength(1);
    expect(links[0]?.textContent).toBe(item.vendor.name);
    expect(links[0]?.getAttribute("href")).toBe(`/vendors/${item.vendor.id}`);
    // And it is the row's only link.
    expect(
      within(rows[index] as HTMLElement).getAllByRole("link"),
    ).toHaveLength(1);
  }

  // Following it opens that vendor's page, with Vendors marked and no tabs.
  await userEvent.click(
    within(vendorCells[0] as HTMLElement).getByRole("link"),
  );
  expect(
    await within(screen.getByRole("main")).findByRole("heading", {
      level: 1,
      name: "Evergreen Landscaping",
    }),
  ).toBeTruthy();
  const side = screen.getByRole("navigation", { name: "Main" });
  expect(
    within(side)
      .getAllByRole("link")
      .filter((link) => link.getAttribute("aria-current") === "page")
      .map((link) => link.textContent),
  ).toEqual(["Vendors"]);
  expect(screen.queryByRole("navigation", { name: "Association" })).toBeNull();
  expect(seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    // The header above the tabs asks its one reading of the association.
    // The test gives it no answer, and the header says it could not load.
    `GET /api/work/associations/${ABBOTT_ID}`,
    `GET /api/associations/${ABBOTT_ID}/bills?status=waiting&limit=50&on=2026-12-15`,
    `GET /api/associations/${ABBOTT_ID}/bills/summary?on=2026-12-15`,
    ASKED,
    PORTAL,
  ]);
});

// --- The vendors' records (docs/specs/v2-vendor-records.md, V2-27, V2-28) ---

type Standing = NonNullable<VendorDetail["standing"]>;
type Role = StaffUser["role"];
type Sent = { idempotency_key: string; payload: Record<string, unknown> };

const TAX_FORM = "/api/commands/record_vendor_tax_form";
const INSURANCE = "/api/commands/record_insurance_certificate";
const LICENSE = "/api/commands/record_vendor_license";
// A name for the instructions a threshold was read in: the page shows the
// name the answer holds, whatever it is.
const READ_IN = "The instructions of the test (Rev. of the test)";

function staff(role: Role): StaffUser {
  const email = `${role}@alder.example.com`;
  return { ...ADMIN, role, email, label: email };
}

function standing(
  state: Standing["state"],
  more: Partial<Standing> = {},
): Standing {
  return {
    state,
    soon_days: 30,
    on: "2026-12-15",
    tax_form_on_file: true,
    insured_through: null,
    licensed_through: null,
    insurance_missing: false,
    insurance_below: false,
    ...more,
  };
}

/** A vendor with no bill, and with what a test gives it. */
function withRecords(more: Partial<VendorDetail>): VendorDetail {
  return {
    ...EVERGREEN,
    totals: NO_BILL,
    by_association: [],
    by_month: [],
    standing: standing("good"),
    ...more,
  };
}

// What is on file for the vendor of these tests: two tax forms, four
// certificates of two kinds and three licenses of two numbers.
const ON_FILE: Pick<VendorDetail, "tax_forms" | "insurance" | "licenses"> = {
  tax_forms: [
    {
      id: "01960000-0000-7000-8000-0000000000f2",
      received_on: "2024-10-11",
      tax_classification: "individual",
      state: "on_file",
    },
    {
      id: "01960000-0000-7000-8000-0000000000f1",
      received_on: "2023-02-03",
      tax_classification: "limited_liability_company",
      state: "replaced",
    },
  ],
  insurance: [
    {
      id: "01960000-0000-7000-8000-0000000000c2",
      kind: "general_liability",
      carrier: "Fenwright <b>Surety</b> Mutual",
      policy_number: "DEMO-GL-458311",
      begins_on: "2026-01-09",
      expires_on: "2027-01-09",
      each_occurrence_cents: 100_000_000,
      total_cents: 200_000_000,
      insured_name: "Evergreen Landscaping LLC",
      also_insured: [],
      name_differs: false,
      state: "expiring",
    },
    {
      id: "01960000-0000-7000-8000-0000000000c1",
      kind: "general_liability",
      carrier: "Fenwright <b>Surety</b> Mutual",
      policy_number: "DEMO-GL-458311",
      begins_on: null,
      each_occurrence_cents: null,
      total_cents: null,
      insured_name: null,
      also_insured: [],
      name_differs: false,
      expires_on: "2026-06-30",
      state: "replaced",
    },
    {
      id: "01960000-0000-7000-8000-0000000000c4",
      kind: "workers_compensation",
      carrier: "Corvane General Mutual",
      policy_number: "DEMO-WC-000042",
      begins_on: null,
      each_occurrence_cents: null,
      total_cents: null,
      insured_name: null,
      also_insured: [],
      name_differs: false,
      expires_on: "2031-05-01",
      state: "in_force",
    },
  ],
  licenses: [
    {
      id: "01960000-0000-7000-8000-0000000000d2",
      license_number: "DEMO-LIC-000100",
      issued_by: "Demo licensing board",
      expires_on: "2031-03-01",
      state: "in_force",
    },
    {
      id: "01960000-0000-7000-8000-0000000000d1",
      license_number: "DEMO-LIC-000200",
      issued_by: "Demo licensing board",
      expires_on: "2026-09-30",
      state: "expired",
    },
  ],
};

/** The page as a signed-in user sees it: the session the app fills is
 * set, as it is before any page is drawn. */
function renderAs(user: StaffUser | null, path = PAGE) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderPage(path);
}

/** The card of that heading. */
function cardOf(heading: string): HTMLElement {
  const card = screen
    .getByRole("heading", { level: 2, name: heading })
    .closest("div.table-card");
  expect(card).not.toBeNull();
  return card as HTMLElement;
}

/** Each cell of a table's body: its text, and the class of each element
 * it holds. */
function cellsOf(table: HTMLElement): [string, string[]][][] {
  const [, ...bodyRows] = within(table).getAllByRole("row");
  return bodyRows.map((row) =>
    Array.from(row.children, (cell) => [
      cell.textContent ?? "",
      Array.from(cell.children, (child) => child.className),
    ]),
  );
}

function sentTo(calls: Request[], path: string): Promise<Sent[]> {
  return Promise.all(
    calls
      .filter(
        (request) =>
          request.method === "POST" && new URL(request.url).pathname === path,
      )
      .map((request) => request.clone().json() as Promise<Sent>),
  );
}

/** Gives a field a value as a browser does when one is chosen or typed in
 * it whole. The event is taken here, so that no line this file held
 * before is changed. */
async function fill(field: HTMLElement, value: string) {
  const { fireEvent } = await import("@testing-library/react");
  fireEvent.change(field, { target: { value } });
}

// protects=V2-27: a vendor's standing stands where "Active" stood: an amber pill with the words of a state that is not good, plain words for good standing, the grey pill before it for a vendor that is not active, and under them a quiet line with the day the standing is of, which is the answer's own;
// fails_when=a state has other words or another colour, "In good standing" is drawn as a pill, the grey pill is missing or stands after the standing, the number of days is not the answer's, or the line shows the day the page asked with and not the day the answer holds;
// no_claim=ten answers, given by the test; a null standing, which shows nothing, is held by the test of the name and the line above.
test.each([
  ["no_tax_form", 30, true, ["No tax form on file", "pill amber"]],
  ["insurance_expired", 30, true, ["Insurance expired", "pill amber"]],
  ["license_expired", 30, true, ["License expired", "pill amber"]],
  [
    "insurance_missing",
    30,
    true,
    ["No liability insurance on file", "pill amber"],
  ],
  [
    "insurance_below",
    30,
    true,
    ["Insurance below what is required", "pill amber"],
  ],
  [
    "insurance_expiring",
    30,
    true,
    ["Insurance expires within 30 days", "pill amber"],
  ],
  [
    "license_expiring",
    45,
    true,
    ["License expires within 45 days", "pill amber"],
  ],
  ["good", 30, true, ["In good standing", "standing-good"]],
  ["no_tax_form", 30, false, ["No tax form on file", "pill amber"]],
  ["good", 30, false, ["In good standing", "standing-good"]],
] as const)(
  "the standing %s, of %i days, active %s, in its place",
  async (state, soonDays, active, expected) => {
    stubFetch({
      [DETAIL]: () =>
        json(
          200,
          withRecords({
            is_active: active,
            // The answer's day is not the day the page asked with.
            standing: standing(state, {
              soon_days: soonDays,
              on: "2026-11-28",
            }),
          }),
        ),
      [PORTAL]: portalWaits,
    });
    const { container } = renderPage();
    const heading = await screen.findByRole("heading", {
      level: 1,
      name: EVERGREEN.name,
    });

    // The name, the line of links, the line under it, the standing, the
    // line of its day, and then the four figures.
    const line = heading.nextElementSibling?.nextElementSibling;
    expect(line?.className).toBe("vendor-line");
    const status = line?.nextElementSibling as HTMLElement;
    expect(status.tagName).toBe("P");
    expect(status.className).toBe("vendor-status");
    const parts = Array.from(status.children, (child) => [
      child.textContent,
      child.className,
    ]);
    expect(parts).toEqual(
      active ? [expected] : [["Inactive", "pill grey"], expected],
    );
    for (const part of status.children) {
      expect(part.tagName).toBe("SPAN");
      expect(part.children).toHaveLength(0);
    }
    const day = status.nextElementSibling as HTMLElement;
    expect(day.tagName).toBe("P");
    expect(day.className).toBe("vendor-standing-day");
    // The answer's own day, in words, and not the day asked.
    expect(day.textContent).toBe("Standing as of Nov 28, 2026");
    expect(day.children).toHaveLength(0);
    expect(day.nextElementSibling?.className).toBe("vendor-figures");
    expect(container.querySelector(".vendor-status .pill.green")).toBeNull();
    expect(screen.queryByText("Active")).toBeNull();
  },
);

// protects=V2-27: what is on file for a vendor stands in three cards, each a table in a card that scrolls sideways, with the spec's columns, its days in words and each row's state as plain words or as an amber pill, and with the number of days the answer gives;
// fails_when=a column, a word or a pill differs from the spec's, a day is left as stored, "In force", "Replaced" or "On file" is a pill, "Expired" or "Expires within" is not an amber one, a card is no `div.table-card` or stands out of order, or a carrier that holds markup becomes an element;
// no_claim=one vendor with nine rows on file and no bill, answered by the test; which row stands and what state it has is the server's to say.
test("the three cards of what is on file, their columns, their days and their states", async () => {
  stubFetch({
    [DETAIL]: () =>
      json(
        200,
        withRecords({
          ...ON_FILE,
          standing: standing("license_expired", { soon_days: 45 }),
        }),
      ),
    [PORTAL]: portalWaits,
  });
  const { container } = renderAs(staff("read_only"));

  const forms = await screen.findByRole("table", { name: "Tax form" });
  const cover = screen.getByRole("table", { name: "Insurance" });
  const licenses = screen.getByRole("table", { name: "Licenses" });
  expect(screen.getAllByRole("table")).toEqual([forms, cover, licenses]);
  for (const table of [forms, cover, licenses]) {
    expect(table.parentElement?.tagName).toBe("DIV");
    expect(table.parentElement?.classList.contains("table-card")).toBe(true);
  }
  // A vendor with no bill: four cards, in order, after the four figures,
  // and then the one line.
  const cards = Array.from(container.querySelectorAll("div.table-card"));
  expect(cards).toHaveLength(4);
  expect(
    cards.map((card) => card.querySelector("h2.vendor-heading")?.textContent),
  ).toEqual(["Tax form", "Insurance", "Licenses", "Payments by year"]);
  expect(cards[0]?.previousElementSibling?.className).toBe("vendor-figures");
  expect(screen.getByText("No bills yet.")).toBeTruthy();

  expect(headersOf(forms)).toEqual(["Received", "Classification", "State"]);
  expect(cellsOf(forms)).toEqual([
    [
      ["Oct 11, 2024", []],
      ["Individual or sole proprietor", []],
      ["On file", []],
    ],
    [
      ["Feb 3, 2023", []],
      ["Limited liability company", []],
      ["Replaced", []],
    ],
  ]);
  expect(headersOf(cover)).toEqual([
    "Cover",
    "Carrier",
    "Policy number",
    "Begins",
    "Expires",
    "Each occurrence",
    "In total",
    "State",
  ]);
  expect(cellsOf(cover)).toEqual([
    [
      ["General liability", []],
      ["Fenwright <b>Surety</b> Mutual", []],
      ["DEMO-GL-458311", []],
      ["Jan 9, 2026", []],
      ["Jan 9, 2027", []],
      ["1,000,000.00", []],
      ["2,000,000.00", []],
      // The number is the answer's.
      ["Expires within 45 days", ["pill amber"]],
    ],
    [
      ["General liability", []],
      ["Fenwright <b>Surety</b> Mutual", []],
      ["DEMO-GL-458311", []],
      // No first day and no amount was recorded: empty cells.
      ["", []],
      ["Jun 30, 2026", []],
      ["", []],
      ["", []],
      ["Replaced", []],
    ],
    [
      ["Workers' compensation", []],
      ["Corvane General Mutual", []],
      ["DEMO-WC-000042", []],
      ["", []],
      ["May 1, 2031", []],
      ["", []],
      ["", []],
      ["In force", []],
    ],
  ]);
  expect(headersOf(licenses)).toEqual([
    "License number",
    "Issued by",
    "Expires",
    "State",
  ]);
  expect(cellsOf(licenses)).toEqual([
    [
      ["DEMO-LIC-000100", []],
      ["Demo licensing board", []],
      ["Mar 1, 2031", []],
      ["In force", []],
    ],
    [
      ["DEMO-LIC-000200", []],
      ["Demo licensing board", []],
      ["Sep 30, 2026", []],
      ["Expired", ["pill amber"]],
    ],
  ]);
  // A carrier that holds markup is shown as the text it is.
  expect(container.querySelector("b")).toBeNull();
  // No day of the cards is left as stored.
  for (const card of cards) {
    expect(card.textContent).not.toMatch(/[0-9]{4}-[0-9]{2}-[0-9]{2}/);
  }
});

// protects=V2-27: each of the seven classifications a vendor can give reads in the spec's words, and each card with nothing on file says so in one line, in a card of its own;
// fails_when=a classification has another word or is shown as stored, an empty card shows a table or other words, or is no `div.table-card`;
// no_claim=answers are given by the test.
test("the seven classifications in words, and the one line of an empty card", async () => {
  const stored = [
    "individual",
    "c_corporation",
    "s_corporation",
    "partnership",
    "trust_or_estate",
    "limited_liability_company",
    "other",
  ];
  stubFetch({
    [DETAIL]: () =>
      json(
        200,
        withRecords({
          tax_forms: stored.map((classification, place) => ({
            id: `01960000-0000-7000-8000-0000000000f${place}`,
            received_on: "2024-01-02",
            tax_classification: classification,
            state: place === 0 ? "on_file" : "replaced",
          })),
        }),
      ),
    [PORTAL]: portalWaits,
  });
  const first = renderPage();
  const forms = await screen.findByRole("table", { name: "Tax form" });
  expect(rowsOf(forms).map((row) => row[1])).toEqual([
    "Individual or sole proprietor",
    "C corporation",
    "S corporation",
    "Partnership",
    "Trust or estate",
    "Limited liability company",
    "Other",
  ]);
  // The other two cards and the year's have nothing: one line each.
  expect(
    ["Insurance", "Licenses", "Payments by year"].map(
      (heading) => cardOf(heading).querySelector("p.status")?.textContent,
    ),
  ).toEqual([
    "No certificate on file.",
    "No license on file.",
    "No payment yet.",
  ]);
  expect(screen.getAllByRole("table")).toEqual([forms]);
  expect(screen.queryByLabelText("Year")).toBeNull();
  first.unmount();
  queryClient.clear();

  // With no tax form on file either: four cards of one line.
  stubFetch({
    [DETAIL]: () =>
      json(200, withRecords({ standing: standing("no_tax_form") })),
    [PORTAL]: portalWaits,
  });
  const { container } = renderPage();
  await screen.findByText("No tax form on file.");
  expect(
    Array.from(
      container.querySelectorAll("div.table-card"),
      (card) => card.textContent,
    ),
  ).toEqual([
    "Tax formNo tax form on file.",
    "InsuranceNo certificate on file.",
    "LicensesNo license on file.",
    "Payments by yearNo payment yet.",
  ]);
  expect(screen.queryByRole("table")).toBeNull();
});

const TAYLOR = { id: ABBOTT_ID, name: "Abbott Townhomes" };
const BOONE = { id: BAKER_ID, name: "Baker Condominiums" };
// Three years: one whose two associations are each below the threshold
// and together above it, one with an association at it, and one that has
// no threshold.
const YEARS: VendorDetail["by_year"] = [
  {
    year: 2026,
    threshold: { cents: 200000, read_in: READ_IN },
    associations: [
      { association: TAYLOR, paid_cents: 150000, reached: false },
      { association: BOONE, paid_cents: 120000, reached: false },
    ],
    paid_cents: 270000,
  },
  {
    year: 2025,
    threshold: { cents: 60000, read_in: "Other instructions of the test" },
    associations: [{ association: TAYLOR, paid_cents: 60000, reached: true }],
    paid_cents: 60000,
  },
  {
    year: 2024,
    threshold: null,
    associations: [
      { association: TAYLOR, paid_cents: 990000, reached: null },
      { association: BOONE, paid_cents: 10000, reached: null },
    ],
    paid_cents: 1000000,
  },
];

// The three sentences of the card's limits, word for word.
const LIMITS =
  "The amounts are the books' own, by the day each payment was made. " +
  '"Reached" compares the two amounts and says nothing of whether a ' +
  "payment is to be reported. This page gives no tax advice and files " +
  "nothing.";

// protects=V2-27: the card of a year states what each association paid the vendor in that year, the threshold of that year with the name of the instructions it was read in and the words that it is a setting, and whether each association reached it; the sum of the rows carries no verdict; and the card says what "Reached" does not say and that the page gives no tax advice;
// fails_when=a verdict is written in the row "All associations", two associations that are each below the threshold read "Reached" because their sum is above it, a year with no threshold shows one or a verdict, the name of the instructions or the words that it is a setting are missing, the line of the tax form or one of the three sentences of the limits differs by a word, or a verdict is a pill;
// no_claim=three years, answered by the test; what was paid and whether it reached the threshold is the server's to work out.
test("the card of a year: the threshold, each association's row, the sum and the limits", async () => {
  stubFetch({
    [DETAIL]: () => json(200, withRecords({ ...ON_FILE, by_year: YEARS })),
    [PORTAL]: portalWaits,
  });
  const { container } = renderPage();
  const table = await screen.findByRole("table", { name: "Payments by year" });
  const card = cardOf("Payments by year");
  const lines = () =>
    Array.from(card.querySelectorAll(":scope > p"), (p) => p.textContent);

  // The newest year is shown when the address names none.
  const year = screen.getByLabelText("Year") as HTMLSelectElement;
  expect(Array.from(year.options, (option) => option.textContent)).toEqual([
    "2026",
    "2025",
    "2024",
  ]);
  expect(year.value).toBe("2026");
  expect(address()).toBe(PAGE);
  // The field stands above the card, as the bills' filter stands above
  // its card.
  expect(year.closest("div.filters")?.nextElementSibling).toBe(card);

  // In the card, in order: the threshold and where it was read, the
  // table, the tax form, and the limits.
  expect(lines()).toEqual([
    "Reporting threshold for payments made in 2026: 2,000.00 for each association that pays.",
    `Read in ${READ_IN}. A setting: check it against the IRS's own text.`,
    "Tax form: On file, received Oct 11, 2024",
    LIMITS,
  ]);
  expect(
    Array.from(card.children, (child) => child.tagName.toLowerCase()),
  ).toEqual(["h2", "p", "p", "table", "p", "p"]);
  expect(headersOf(table)).toEqual([
    "Association",
    "Paid in 2026",
    "Against the threshold",
  ]);
  // Each below the threshold, and together above it: both read "Not
  // reached", and the sum has an empty last cell.
  expect(rowsOf(table)).toEqual([
    ["Abbott Townhomes", "1,500.00", "Not reached"],
    ["Baker Condominiums", "1,200.00", "Not reached"],
    ["All associations", "2,700.00", ""],
  ]);
  // A verdict is plain words, and no state.
  expect(table.querySelector(".pill")).toBeNull();
  expect(card.querySelector(".pill")).toBeNull();

  // 2025: at the threshold, which is that year's own.
  await userEvent.selectOptions(year, "2025");
  expect(address()).toBe(`${PAGE}?year=2025`);
  expect(lines().slice(0, 2)).toEqual([
    "Reporting threshold for payments made in 2025: 600.00 for each association that pays.",
    "Read in Other instructions of the test. A setting: check it against the IRS's own text.",
  ]);
  expect(headersOf(table)[1]).toBe("Paid in 2025");
  expect(
    rowsOf(screen.getByRole("table", { name: "Payments by year" })),
  ).toEqual([
    ["Abbott Townhomes", "600.00", "Reached"],
    ["All associations", "600.00", ""],
  ]);

  // 2024: no threshold is set, and no row has a verdict.
  await userEvent.selectOptions(year, "2024");
  expect(address()).toBe(`${PAGE}?year=2024`);
  expect(lines()).toEqual([
    "No threshold is set for 2024.",
    "Tax form: On file, received Oct 11, 2024",
    LIMITS,
  ]);
  expect(
    rowsOf(screen.getByRole("table", { name: "Payments by year" })),
  ).toEqual([
    ["Abbott Townhomes", "9,900.00", ""],
    ["Baker Condominiums", "100.00", ""],
    ["All associations", "10,000.00", ""],
  ]);
  expect(card.textContent).not.toContain("Reached ");
  expect(container.querySelector(".vendor-years .pill")).toBeNull();
});

// protects=V2-27: the line of the tax form in the year's card says that none is on file where none is, and the year of the address is the one shown, the newest where the address names none it has;
// fails_when=the line says a form is on file where the answer holds none, an address with `?year=` shows another year, or a year the vendor has no payment in shows anything but the newest;
// no_claim=answers are given by the test.
test.each([
  ["?year=2025", "2025"],
  ["?year=2024&on=2026-11-28", "2024"],
  ["?year=1999", "2026"],
  ["?year=", "2026"],
])(
  "the address %s shows the year %s, and the tax form's line says none is on file",
  async (search, shown) => {
    stubFetch({
      [DETAIL]: () =>
        json(
          200,
          withRecords({ by_year: YEARS, standing: standing("no_tax_form") }),
        ),
      [PORTAL]: portalWaits,
    });
    renderPage(`${PAGE}${search}`);
    await screen.findByRole("table", { name: "Payments by year" });

    expect((screen.getByLabelText("Year") as HTMLSelectElement).value).toBe(
      shown,
    );
    const card = cardOf("Payments by year");
    expect(
      Array.from(card.querySelectorAll(":scope > p"), (p) => p.textContent),
    ).toContain("Tax form: No tax form on file");
    expect(card.textContent).toContain(LIMITS);
    expect(address()).toBe(`${PAGE}${search}`);
  },
);

// protects=V2-27: the field Year and the filter of the bills each keep the other's part of the address, and the day; the vendor is asked with the day the address names, and the link back to the list carries it;
// fails_when=choosing a year drops the bills' filter or the day, choosing a filter drops the year or the day, the vendor is asked with today where the address names a day, or the link to the list loses the day;
// no_claim=answers are given by the test, which puts a fixed day in the place of today.
test("the year, the bills' filter and the day keep each other in the address", async () => {
  const { seen } = stubFetch({
    [DETAIL]: () =>
      json(200, {
        ...EVERGREEN,
        ...ON_FILE,
        by_year: YEARS,
        standing: standing("good", { on: "2026-11-28" }),
      }),
    [PORTAL]: portalWaits,
    [BILLS]: () => json(200, billPage([PAID])),
  });
  renderPage(`${PAGE}?on=2026-11-28`);
  await screen.findByRole("table", { name: "Bills" });

  // The vendor is asked with the address's day, and the link back to
  // the list carries it.
  expect(seen()[0]).toBe(`${DETAIL}?on=2026-11-28`);
  expect(
    screen.getByRole("link", { name: "Vendors" }).getAttribute("href"),
  ).toBe("/vendors?on=2026-11-28");
  // Seven cards for a vendor with bills.
  expect(document.querySelectorAll("div.table-card")).toHaveLength(7);

  await userEvent.selectOptions(screen.getByLabelText("Year"), "2025");
  expect(address()).toBe(`${PAGE}?on=2026-11-28&year=2025`);
  await userEvent.selectOptions(screen.getByLabelText("Status"), "Paid");
  expect(address()).toBe(`${PAGE}?on=2026-11-28&year=2025&status=paid`);
  expect((screen.getByLabelText("Year") as HTMLSelectElement).value).toBe(
    "2025",
  );
  await userEvent.selectOptions(screen.getByLabelText("Year"), "2024");
  expect(address()).toBe(`${PAGE}?on=2026-11-28&year=2024&status=paid`);
  await userEvent.selectOptions(screen.getByLabelText("Status"), "All");
  expect(address()).toBe(`${PAGE}?on=2026-11-28&year=2024`);
  // The vendor was asked once, with that day, and never without one.
  await vi.waitFor(() =>
    expect(seen().filter((request) => request.includes("/bills"))).toEqual([
      `${BILLS}?limit=50`,
      `${BILLS}?status=paid&limit=50`,
      `${BILLS}?limit=50`,
    ]),
  );
  expect(seen().filter((request) => !request.includes("/bills"))).toEqual([
    `${DETAIL}?on=2026-11-28`,
    PORTAL,
  ]);
});

// protects=V2-28: no form is open when the page opens, each of the three cards offers its button to an admin, a manager and an accountant and to no one else, and pressing one opens its form in the card, under the table, with the spec's fields;
// fails_when=a form is open at first, a read-only member or a page with no session is offered a button, a role of the three is not, a form has another field, lacks a limit or its "Cancel", or opens outside its card;
// no_claim=the server decides who may record: the page only chooses who is offered a button.
test.each([
  ["admin", true],
  ["manager", true],
  ["accountant", true],
  ["read_only", false],
  [null, false],
] as const)("the buttons that open a form, for %s", async (role, offered) => {
  stubFetch({
    [DETAIL]: () => json(200, withRecords({ ...ON_FILE, by_year: YEARS })),
    [PORTAL]: portalWaits,
  });
  const { container } = renderAs(role === null ? null : staff(role));
  await screen.findByRole("table", { name: "Tax form" });

  // No form is open when the page opens.
  expect(container.querySelector("form")).toBeNull();
  const opening = [
    "Record a tax form",
    "Record a certificate",
    "Record a license",
  ];
  expect(
    screen.queryAllByRole("button").map((button) => button.textContent),
  ).toEqual(offered ? opening : []);
  if (!offered) {
    return;
  }

  // Each button stands in its own card, under the table, and opens its
  // form there.
  const cards = ["Tax form", "Insurance", "Licenses"].map(cardOf);
  for (const [place, words] of opening.entries()) {
    const card = cards[place] as HTMLElement;
    const button = within(card).getByRole("button", { name: words });
    expect(button.closest("p")?.previousElementSibling?.tagName).toBe("TABLE");
    await userEvent.click(button);
    expect(within(card).queryByRole("button", { name: words })).toBeNull();
    const form = card.querySelector("form");
    expect(form?.previousElementSibling?.tagName).toBe("TABLE");
  }
  expect(container.querySelectorAll("form")).toHaveLength(3);
  // The kinds of cover are two boxes, neither ticked, and the fields of one
  // stand under it once it is ticked.
  const boxes = within(cards[1] as HTMLElement).getAllByRole(
    "checkbox",
  ) as HTMLInputElement[];
  expect(boxes.map((box) => box.checked)).toEqual([false, false]);
  expect(cards[1]?.querySelectorAll("form label")).toHaveLength(4);
  for (const box of boxes) {
    await userEvent.click(box);
  }
  // The fields of each form, with the server's limits. Each is required
  // but the names of others insured, the boxes and the two amounts.
  const fields = cards.map((card) =>
    Array.from(card.querySelectorAll("form label"), (label) => {
      const field = label.querySelector("input, select, textarea") as
        | HTMLInputElement
        | HTMLSelectElement;
      return [
        // A box stands before its words, and every other field after them.
        (field as HTMLInputElement).type === "checkbox"
          ? label.textContent
          : label.firstChild?.textContent,
        field.tagName === "SELECT"
          ? "select"
          : (field as HTMLInputElement).type,
        field.required,
        field.tagName === "SELECT" ? -1 : (field as HTMLInputElement).maxLength,
      ];
    }),
  );
  expect(fields).toEqual([
    [
      ["Received on", "date", true, -1],
      ["Tax classification", "select", true, -1],
    ],
    [
      ["Insured name", "text", true, 200],
      ["Others insured, one a line (optional)", "textarea", false, -1],
      ["General liability", "checkbox", false, -1],
      ["Carrier", "text", true, 200],
      ["Policy number", "text", true, 40],
      ["First day", "date", true, -1],
      ["Last day", "date", true, -1],
      ["Amount for each occurrence (optional)", "text", false, -1],
      ["Amount in total (optional)", "text", false, -1],
      ["Workers' compensation", "checkbox", false, -1],
      ["Carrier", "text", true, 200],
      ["Policy number", "text", true, 40],
      ["First day", "date", true, -1],
      ["Last day", "date", true, -1],
    ],
    [
      ["License number", "text", true, 40],
      ["Issued by", "text", true, 200],
      ["Expires on", "date", true, -1],
    ],
  ]);
  // The seven classifications, after an empty choice.
  expect(
    Array.from(
      (
        within(cards[0] as HTMLElement).getByLabelText(
          "Tax classification",
        ) as HTMLSelectElement
      ).options,
      (option) => [option.value, option.textContent],
    ),
  ).toEqual([
    ["", "Choose a classification"],
    ["individual", "Individual or sole proprietor"],
    ["c_corporation", "C corporation"],
    ["s_corporation", "S corporation"],
    ["partnership", "Partnership"],
    ["trust_or_estate", "Trust or estate"],
    ["limited_liability_company", "Limited liability company"],
    ["other", "Other"],
  ]);
  // Each form has its own button and "Cancel", which closes it and sends
  // nothing.
  expect(
    cards.map((card) =>
      Array.from(card.querySelectorAll("form button"), (button) => [
        button.textContent,
        (button as HTMLButtonElement).type,
      ]),
    ),
  ).toEqual([
    [
      ["Record tax form", "submit"],
      ["Cancel", "button"],
    ],
    [
      ["Record certificate", "submit"],
      ["Cancel", "button"],
    ],
    [
      ["Record license", "submit"],
      ["Cancel", "button"],
    ],
  ]);
  for (const card of cards) {
    await userEvent.click(within(card).getByRole("button", { name: "Cancel" }));
  }
  expect(container.querySelector("form")).toBeNull();
  expect(
    screen.getAllByRole("button").map((button) => button.textContent),
  ).toEqual(opening);
});

// protects=V2-28: each form sends its one command through the action layer with the payload the spec gives it and nothing else, under a key that a second press of an unchanged form sends again; when the command is carried out the form closes, the vendor is read again and a line says what was recorded;
// fails_when=a form sends another command, a field more or less, a text with the spaces it was typed with, a new key for an unchanged form or the same key for a changed one; the form stays open after the command was carried out, the vendor is not read again, or the line has other words;
// no_claim=the commands are answered by the test; what the server stores is the server's tests'.
test("each form sends its one command, and a carried-out command closes the form and reads the vendor again", async () => {
  let recorded = 0;
  const done = (result: Record<string, string>) => () => {
    recorded += 1;
    return json(200, {
      outcome: "executed",
      result,
      audit_id: "01960000-0000-7000-8000-00000000aaaa",
    });
  };
  const { calls, seen } = stubFetch({
    [DETAIL]: () => json(200, withRecords(recorded === 0 ? {} : ON_FILE)),
    [PORTAL]: portalWaits,
    [`POST ${TAX_FORM}`]: done({ tax_form_id: VENDOR_ID }),
    [`POST ${INSURANCE}`]: done({}),
    [`POST ${LICENSE}`]: done({ license_id: VENDOR_ID }),
  });
  renderAs(staff("accountant"));
  await screen.findByText("No tax form on file.");

  // The tax form: a day and a classification.
  let card = cardOf("Tax form");
  await userEvent.click(
    within(card).getByRole("button", { name: "Record a tax form" }),
  );
  await fill(within(card).getByLabelText("Received on"), "2024-10-11");
  await userEvent.selectOptions(
    within(card).getByLabelText("Tax classification"),
    "Limited liability company",
  );
  await userEvent.click(
    within(card).getByRole("button", { name: "Record tax form" }),
  );
  // The form closes, the vendor is read again, and a line says so.
  const said = await within(card).findByRole("status");
  expect(said.textContent).toBe("Tax form recorded.");
  expect(card.querySelector("form")).toBeNull();
  expect(await within(card).findByRole("table")).toBeTruthy();
  expect(
    within(card).getByRole("button", { name: "Record a tax form" }),
  ).toBeTruthy();
  expect(seen()).toEqual([ASKED, PORTAL, `POST ${TAX_FORM}`, ASKED]);
  const forms = await sentTo(calls, TAX_FORM);
  expect(forms.map((sent) => sent.payload)).toEqual([
    {
      vendor_id: VENDOR_ID,
      received_on: "2024-10-11",
      tax_classification: "limited_liability_company",
    },
  ]);

  // The certificate: a text typed with a space before and after is sent
  // without them.
  card = cardOf("Insurance");
  await userEvent.click(
    within(card).getByRole("button", { name: "Record a certificate" }),
  );
  await userEvent.type(
    within(card).getByLabelText("Insured name"),
    " Evergreen Landscaping LLC ",
  );
  await userEvent.click(
    within(card).getByRole("checkbox", { name: "Workers' compensation" }),
  );
  await userEvent.type(
    within(card).getByLabelText("Carrier"),
    " Corvane General Mutual ",
  );
  await userEvent.type(
    within(card).getByLabelText("Policy number"),
    "DEMO-WC-000042",
  );
  await fill(within(card).getByLabelText("First day"), "2026-05-01");
  await fill(within(card).getByLabelText("Last day"), "2031-05-01");
  await userEvent.click(
    within(card).getByRole("button", { name: "Record certificate" }),
  );
  expect((await within(card).findByRole("status")).textContent).toBe(
    "Certificate recorded.",
  );
  expect(card.querySelector("form")).toBeNull();
  expect((await sentTo(calls, INSURANCE)).map((sent) => sent.payload)).toEqual([
    {
      vendor_id: VENDOR_ID,
      insured_name: "Evergreen Landscaping LLC",
      also_insured: [],
      covers: [
        {
          kind: "workers_compensation",
          carrier: "Corvane General Mutual",
          policy_number: "DEMO-WC-000042",
          begins_on: "2026-05-01",
          expires_on: "2031-05-01",
          each_occurrence_cents: null,
          total_cents: null,
        },
      ],
    },
  ]);

  // The license.
  card = cardOf("Licenses");
  await userEvent.click(
    within(card).getByRole("button", { name: "Record a license" }),
  );
  await userEvent.type(
    within(card).getByLabelText("License number"),
    "DEMO-LIC-000100",
  );
  await userEvent.type(
    within(card).getByLabelText("Issued by"),
    "Demo licensing board",
  );
  await fill(within(card).getByLabelText("Expires on"), "2031-03-01");
  await userEvent.click(
    within(card).getByRole("button", { name: "Record license" }),
  );
  expect((await within(card).findByRole("status")).textContent).toBe(
    "License recorded.",
  );
  expect((await sentTo(calls, LICENSE)).map((sent) => sent.payload)).toEqual([
    {
      vendor_id: VENDOR_ID,
      license_number: "DEMO-LIC-000100",
      issued_by: "Demo licensing board",
      expires_on: "2031-03-01",
    },
  ]);
  // Three commands, each followed by one reading of the vendor, and
  // nothing else was sent.
  expect(seen()).toEqual([
    ASKED,
    PORTAL,
    `POST ${TAX_FORM}`,
    ASKED,
    `POST ${INSURANCE}`,
    ASKED,
    `POST ${LICENSE}`,
    ASKED,
  ]);
  // Each command under a key of its own.
  const keys = [
    ...(await sentTo(calls, TAX_FORM)),
    ...(await sentTo(calls, INSURANCE)),
    ...(await sentTo(calls, LICENSE)),
  ].map((sent) => sent.idempotency_key);
  expect(new Set(keys).size).toBe(3);
  for (const key of keys) {
    expect(key).toMatch(/^[0-9a-f-]{36}$/);
  }
});

// protects=V2-28: a command that is not carried out leaves the form as it is and says why in the spec's words: that the role cannot do it, that it could not be saved, or that the result is not known, after which the vendor is read again; a second press of the unchanged form sends the same key, so that a command that had in fact been carried out replays, and a changed form sends a new one; while a command is sent both buttons of the form are disabled; "Cancel" and a required field left empty send nothing;
// fails_when=a refusal closes the form or empties it, shows other words, a 403 reads as a failure to save, no answer is shown as a refusal or does not read the vendor again, an unchanged form is sent under a new key or a changed one under the old, a button can be pressed while a command is sent, or an empty required field or "Cancel" sends a command;
// no_claim=the answers are given by the test; a browser's own hint for an empty required field is not tried.
test("a refusal keeps the form and says why, and an unchanged form is sent again under its key", async () => {
  let answer: (() => Response | Promise<Response>) | undefined;
  const { calls, seen } = stubFetch({
    [DETAIL]: () => json(200, withRecords({})),
    [PORTAL]: portalWaits,
    [`POST ${LICENSE}`]: () => {
      if (answer === undefined) {
        throw new TypeError("Failed to fetch");
      }
      return answer();
    },
  });
  const refused = (status: number, code: string) => () =>
    json(status, {
      outcome: status === 403 ? "denied_permission" : "rejected_invalid",
      error_code: code,
      detail: code,
      audit_id: "01960000-0000-7000-8000-00000000aaaa",
    });
  renderAs(staff("manager"));
  await screen.findByText("No license on file.");
  const card = cardOf("Licenses");
  const number = () => within(card).getByLabelText("License number");
  const submit = () =>
    within(card).getByRole("button", { name: "Record license" });
  const cancel = () => within(card).getByRole("button", { name: "Cancel" });
  const sent = async () =>
    (await sentTo(calls, LICENSE)).map((one) => [
      one.idempotency_key,
      one.payload.license_number,
    ]);

  await userEvent.click(
    within(card).getByRole("button", { name: "Record a license" }),
  );
  // A required field left empty sends nothing: first every field, then
  // the day alone.
  await userEvent.click(submit());
  await userEvent.type(number(), "DEMO-LIC-000300");
  await userEvent.type(within(card).getByLabelText("Issued by"), "   ");
  await userEvent.click(submit());
  await userEvent.type(
    within(card).getByLabelText("Issued by"),
    "Demo licensing board",
  );
  await userEvent.click(submit());
  expect(await sent()).toEqual([]);
  expect(card.querySelector("form")).not.toBeNull();
  await fill(within(card).getByLabelText("Expires on"), "2031-03-01");

  // 403: the role cannot do this. The form stays, with what was typed.
  answer = refused(403, "forbidden");
  await userEvent.click(submit());
  const alert = await within(card).findByRole("alert");
  expect(alert.textContent).toBe("Your role cannot do this.");
  expect(alert.classList.contains("error")).toBe(true);
  expect((number() as HTMLInputElement).value).toBe("DEMO-LIC-000300");
  expect(seen()).toEqual([ASKED, PORTAL, `POST ${LICENSE}`]);

  // 422: could not save. The unchanged form goes under the same key.
  answer = refused(422, "validation_error");
  await userEvent.click(submit());
  await vi.waitFor(() =>
    expect(within(card).getByRole("alert").textContent).toBe(
      "Could not save. Try again.",
    ),
  );
  expect(card.querySelector("form")).not.toBeNull();
  // And a 409 or a 500 reads the same.
  answer = refused(500, "internal_error");
  await userEvent.click(submit());
  await vi.waitFor(async () => expect(await sent()).toHaveLength(3));
  expect(within(card).getByRole("alert").textContent).toBe(
    "Could not save. Try again.",
  );
  const first = await sent();
  expect(new Set(first.map(([key]) => key)).size).toBe(1);

  // No answer: the result is not known, the vendor is read again, and the
  // form stays, so that the same press sends the same key.
  answer = undefined;
  await userEvent.click(submit());
  await vi.waitFor(() =>
    expect(within(card).getByRole("alert").textContent).toBe(
      "The result is not known. The page has been read again.",
    ),
  );
  expect(seen().slice(-2)).toEqual([`POST ${LICENSE}`, ASKED]);
  expect(card.querySelector("form")).not.toBeNull();
  expect((number() as HTMLInputElement).value).toBe("DEMO-LIC-000300");
  expect(new Set((await sent()).map(([key]) => key)).size).toBe(1);

  // A changed form is another submission: a new key.
  await userEvent.type(number(), "-B");
  answer = refused(422, "validation_error");
  await userEvent.click(submit());
  await vi.waitFor(async () => expect(await sent()).toHaveLength(5));
  const all = await sent();
  expect(all[4]?.[1]).toBe("DEMO-LIC-000300-B");
  expect(all[4]?.[0]).not.toBe(all[3]?.[0]);

  // While a command is sent, both buttons of the form are disabled.
  let release: ((response: Response) => void) | undefined;
  answer = () =>
    new Promise<Response>((resolve) => {
      release = resolve;
    });
  await userEvent.click(submit());
  await vi.waitFor(() => expect(release).toBeDefined());
  expect((submit() as HTMLButtonElement).disabled).toBe(true);
  expect((cancel() as HTMLButtonElement).disabled).toBe(true);
  // A press while it is sent sends nothing more.
  await userEvent.click(submit());
  expect(await sent()).toHaveLength(6);
  release?.(refused(409, "conflict")());
  await vi.waitFor(() =>
    expect((submit() as HTMLButtonElement).disabled).toBe(false),
  );
  expect((cancel() as HTMLButtonElement).disabled).toBe(false);

  // "Cancel" sends nothing and closes the form; opened again it is empty.
  const before = seen().length;
  await userEvent.click(cancel());
  expect(card.querySelector("form")).toBeNull();
  expect(seen()).toHaveLength(before);
  await userEvent.click(
    within(card).getByRole("button", { name: "Record a license" }),
  );
  expect((number() as HTMLInputElement).value).toBe("");
  expect(within(card).queryByRole("alert")).toBeNull();
});

// protects=look rule 14, for the three forms of what is on file: when a form opens the keyboard's place is in its first field, and when it closes, on "Cancel" and once its command is carried out, the keyboard's place is on the button that opened it;
// fails_when=a form opens with the keyboard's place left on the page, in another field or in another card's form, or a form that closes leaves it on nothing, on the form's own button or on another card's button;
// no_claim=the three forms as jsdom draws them, with the commands answered by the test; what a screen reader says when the place moves is not heard here.
test("a form opens with the keyboard's place in its first field, and gives it back to its button", async () => {
  stubFetch({
    [DETAIL]: () => json(200, withRecords(ON_FILE)),
    [PORTAL]: portalWaits,
    [`POST ${LICENSE}`]: () =>
      json(200, {
        outcome: "executed",
        result: { license_id: VENDOR_ID },
        audit_id: "01960000-0000-7000-8000-00000000aaaa",
      }),
  });
  renderAs(staff("manager"));
  await screen.findByRole("table", { name: "Tax form" });

  const forms: [string, string, string][] = [
    ["Tax form", "Record a tax form", "Received on"],
    ["Insurance", "Record a certificate", "Insured name"],
    ["Licenses", "Record a license", "License number"],
  ];
  for (const [heading, words, first] of forms) {
    const card = cardOf(heading);
    await userEvent.click(within(card).getByRole("button", { name: words }));
    // The first field of that card's form, and no other.
    expect(document.activeElement).toBe(within(card).getByLabelText(first));
    expect(card.querySelector("form label")?.firstChild?.textContent).toBe(
      first,
    );
    // "Cancel" closes the form and gives the place back to its button.
    await userEvent.click(within(card).getByRole("button", { name: "Cancel" }));
    expect(card.querySelector("form")).toBeNull();
    expect(document.activeElement).toBe(
      within(card).getByRole("button", { name: words }),
    );
  }

  // A second form, opened while a first is open, takes the place into its
  // own first field, and closing the first leaves it there.
  const taxes = cardOf("Tax form");
  const licenses = cardOf("Licenses");
  await userEvent.click(
    within(taxes).getByRole("button", { name: "Record a tax form" }),
  );
  await userEvent.click(
    within(licenses).getByRole("button", { name: "Record a license" }),
  );
  expect(document.activeElement).toBe(
    within(licenses).getByLabelText("License number"),
  );

  // A command that is carried out closes its form: the place is on the
  // button that opened it, and the line says what was recorded.
  await userEvent.type(
    within(licenses).getByLabelText("License number"),
    "DEMO-LIC-000042",
  );
  await userEvent.type(
    within(licenses).getByLabelText("Issued by"),
    "Demo licensing board",
  );
  await fill(within(licenses).getByLabelText("Expires on"), "2031-05-01");
  await userEvent.click(
    within(licenses).getByRole("button", { name: "Record license" }),
  );
  expect((await within(licenses).findByRole("status")).textContent).toBe(
    "License recorded.",
  );
  expect(licenses.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(
    within(licenses).getByRole("button", { name: "Record a license" }),
  );
  // The other form is as it was, open.
  expect(taxes.querySelector("form")).not.toBeNull();
});

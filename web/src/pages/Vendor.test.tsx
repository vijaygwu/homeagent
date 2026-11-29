// One vendor's page (docs/specs/m3-3-vendor-page.md, VP-7), and the link
// that leads to it from the bills page of an association (VP-9). Requests
// are stubbed: a request the test does not list fails the test by itself.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import type { components } from "../api/schema";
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
  expect(seen()).toEqual([ASKED, ASKED]);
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
      expect(seen()).toEqual([ASKED]);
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
  expect(seen()).toEqual([ASKED, `${BILLS}?limit=50`]);
});

// protects=the filter of a vendor's bills is kept in the address and sent to the server, "Load more" asks for the next page with the cursor under the same filter, and a filter that finds none says so;
// fails_when=the filter is not in the address or not in the request, the cursor or the filter is lost at "Load more", the first page's rows are lost, an address with a filter is not asked for, or an empty answer shows a table;
// no_claim=answers are given by the test; the vendor is asked for once and not again at a change of the filter.
test("the filter is kept in the address, and Load more asks with the cursor and the status", async () => {
  const { seen } = stubFetch({
    [DETAIL]: () => json(200, EVERGREEN),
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
  await vi.waitFor(() => expect(seen()).toHaveLength(6));
  expect(seen()).toEqual([
    ASKED,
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
    // The bills page asks for its three figures beside its list.
    [`GET /api/associations/${ABBOTT_ID}/bills/summary`]: () =>
      json(200, {
        open: { count: 0, amount_cents: 0 },
        approved: { count: 0, amount_cents: 0 },
        waiting: { count: 0, amount_cents: 0 },
      }),
    [DETAIL]: () =>
      json(200, {
        ...EVERGREEN,
        totals: NO_BILL,
        by_association: [],
        by_month: [],
      }),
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
    `GET /api/associations/${ABBOTT_ID}/bills/summary`,
    ASKED,
  ]);
});

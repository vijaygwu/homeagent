import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { expect, test, vi } from "vitest";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { ADMIN, json, renderAt, stubFetch } from "../test/helpers";
import { BoardPacket } from "./BoardPacket";
import sampleText from "./board-packet-v1.sample.json?raw";
import {
  amountText,
  makerText,
  methodText,
  monthInWords,
  savedActorText,
  utcDay,
} from "./packetText";
import packetTextSource from "./packetText.ts?raw";
import { Receivables } from "./statementTables";

type Packet = components["schemas"]["BoardPacketOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PACKETS = `/associations/${ASSOCIATION_ID}/board-packets`;
const NOTE =
  "Dues are coming in on time: one home is behind and one has paid ahead.\n" +
  "The roof of the clubhouse was repaired from the reserve fund, which is why that fund shows a small loss this month.";
// The eight sections, in the order the packet shows them.
const SECTIONS = [
  "Manager's note",
  "Summary",
  "Balance sheet",
  "Income statement against the budget",
  "Owners who owe",
  "Unpaid bills",
  "Bank reconciliations",
  "Payments made",
];
const AGES = ["0 to 30 days", "31 to 60 days", "61 to 90 days", "Over 90 days"];
const EMPTY = ["", "", "", "", "", "", ""];

/** The tracked sample, parsed afresh, so that a test may change its copy. */
function sample(): Packet {
  return JSON.parse(sampleText);
}

/** The packet page at the address of `packet`, answered with it. */
function renderPacket(
  packet: Packet,
  user: StaffUser = ADMIN,
  associationId = ASSOCIATION_ID,
) {
  const stub = stubFetch({
    [`GET /api/board-packets/${packet.id}`]: () => json(200, packet),
  });
  queryClient.setQueryData(SESSION_KEY, user);
  const page = renderAt(
    `/associations/${associationId}/board-packets/${packet.id}`,
    <Routes>
      <Route
        path="/associations/:associationId/board-packets/:packetId"
        element={<BoardPacket />}
      />
    </Routes>,
  );
  return { ...stub, ...page };
}

/** One line of a part of the page: a paragraph or a heading as its text,
 * and a row of a table as the texts of its cells. */
type Line = string | string[];

/**
 * Every line of a part of the page, in order: each row of each table, and
 * everything outside the tables. The lines together are the whole text of
 * the part: `whole` requires it.
 */
function linesOf(root: Element): Line[] {
  const lines: Line[] = [];
  const walk = (node: Element) => {
    for (const child of Array.from(node.children)) {
      if (child.tagName === "TABLE") {
        for (const row of Array.from(child.querySelectorAll("tr"))) {
          lines.push(
            Array.from(row.children).map((cell) => cell.textContent ?? ""),
          );
        }
      } else if (child.tagName === "SECTION" || child.tagName === "HEADER") {
        walk(child);
      } else {
        lines.push(child.textContent ?? "");
      }
    }
  };
  walk(root);
  return lines;
}

/** The lines of a part, having checked that they are its whole text. */
function whole(root: Element): Line[] {
  const lines = linesOf(root);
  expect(lines.flat().join("")).toBe(root.textContent);
  return lines;
}

function region(name: string): HTMLElement {
  return screen.getByRole("region", { name });
}

function cover(): Element {
  const found = document.querySelector(".board-packet > .packet-cover");
  if (!found) {
    throw new Error("the page has no cover");
  }
  return found;
}

/** The headings of the sections, in the order the page has them. */
function sectionHeadings(): string[] {
  return Array.from(document.querySelectorAll(".board-packet > section")).map(
    (section) => section.querySelector("h2")?.textContent ?? "",
  );
}

async function loaded(): Promise<void> {
  await screen.findByRole("region", { name: "Summary" });
}

// protects=a person reads the whole packet in order, with the note as plain text;
// fails_when=a section is missing or out of order, a figure is wrong, or the note is rendered as HTML;
// no_claim=requests are stubbed.
test("test_packet_page_sections", async () => {
  const packet = sample();
  const { seen, container } = renderPacket(packet);
  await loaded();

  // The outermost element, the links, and the Print button after them.
  const outer = container.firstElementChild as HTMLElement;
  expect(outer.className).toBe("board-packet");
  const links = outer.firstElementChild as HTMLElement;
  expect(links.tagName).toBe("P");
  expect(links.className).toBe("page-links");
  expect(
    Array.from(links.querySelectorAll("a")).map((link) => [
      link.textContent,
      link.getAttribute("href"),
    ]),
  ).toEqual([
    // The one link, back to the packet's list, and no other.
    ["Board packets", PACKETS],
  ]);
  const print = links.nextElementSibling as HTMLElement;
  expect([print.tagName, print.textContent]).toEqual(["BUTTON", "Print"]);
  expect(print.nextElementSibling).toBe(cover());

  // The one <h1> is the association's name as the content saved it, and
  // the eight <h2> follow in order, each naming its section as a region.
  expect(
    screen.getAllByRole("heading", { level: 1 }).map((h1) => h1.textContent),
  ).toEqual(["Abbott Townhomes"]);
  expect(sectionHeadings()).toEqual(SECTIONS);
  expect(
    screen.getAllByRole("heading", { level: 2 }).map((h2) => h2.textContent),
  ).toEqual(SECTIONS);
  const sections = Array.from(
    document.querySelectorAll(".board-packet > section"),
  );
  SECTIONS.forEach((name, index) => {
    expect(region(name)).toBe(sections[index]);
  });

  // 1. The cover, line by line.
  expect(whole(cover())).toEqual([
    "Abbott Townhomes",
    "Board packet",
    "February 2025",
    "Prepared on 2025-03-05 by manager@alder.example.com",
    "Alder Management",
    "Version 1 of 2",
    "A newer version of this packet exists. Open the latest version",
  ]);
  expect(
    within(cover() as HTMLElement)
      .getByRole("link", { name: "Open the latest version" })
      .getAttribute("href"),
  ).toBe(`${PACKETS}/01960000-0000-7000-8000-0000000000c2`);

  // 2. The note, as text, in the element the style sheet keeps the line
  // breaks of.
  expect(whole(region("Manager's note"))).toEqual(["Manager's note", NOTE]);
  const note = region("Manager's note").querySelector(".packet-note");
  expect(note?.textContent).toBe(NOTE);
  expect(note?.children).toHaveLength(0);

  // 3. The summary: a column for each fund and five rows, and then the
  // eleven lines.
  expect(whole(region("Summary"))).toEqual([
    "Summary",
    ["", "Operating fund", "Reserve fund"],
    ["Cash", "6,318.00", "2,910.00"],
    ["Result of the month", "418.00", "-3.00"],
    ["Result of the year so far", "858.00", "117.00"],
    ["Budgeted result of the year so far", "900.00", "40.00"],
    ["Fund balance", "5,858.00", "3,117.00"],
    ["Units that owe", "1"],
    ["Owed by owners", "250.00"],
    ["Owed by owners over 90 days", "0.00"],
    ["Units in credit", "1"],
    ["Paid ahead by owners", "450.00"],
    ["Vendors owed", "2"],
    ["Owed to vendors", "53.00"],
    ["Owed to vendors over 90 days", "0.00"],
    ["Payments made", "3"],
    ["Total of payments", "132.00"],
    ["Bank accounts reconciled", "2"],
  ]);
  expect(
    within(region("Summary"))
      .getAllByRole("table")
      .map((table) => table.getAttribute("aria-label")),
  ).toEqual([
    "Summary by fund",
    "Summary of owners, vendors, payments and bank",
  ]);

  // 4. The balance sheet, drawn by the statements page's component.
  expect(whole(region("Balance sheet"))).toEqual([
    "Balance sheet",
    "As of 2025-02-28",
    "Operating fund",
    ["Account", "Amount"],
    ["Assets"],
    ["Operating cash", "6,318.00"],
    ["Assessments receivable", "250.00"],
    ["Total assets", "6,568.00"],
    ["Liabilities"],
    ["Accounts payable", "20.00"],
    ["Prepaid assessments", "450.00"],
    ["Due to (from) reserve fund", "240.00"],
    ["Total liabilities", "710.00"],
    ["Fund balance"],
    ["Operating fund balance", "5,000.00"],
    ["Results of earlier years", ""],
    ["Net income, year to date", "858.00"],
    ["Fund balance, end of month", "5,858.00"],
    ["Total liabilities and fund balance", "6,568.00"],
    "In balance",
    "Reserve fund",
    ["Account", "Amount"],
    ["Assets"],
    ["Reserve cash", "2,910.00"],
    ["Due from (to) operating fund", "240.00"],
    ["Total assets", "3,150.00"],
    ["Liabilities"],
    ["Accounts payable, reserve", "33.00"],
    ["Total liabilities", "33.00"],
    ["Fund balance"],
    ["Replacement fund balance", "3,000.00"],
    ["Results of earlier years", ""],
    ["Net income, year to date", "117.00"],
    ["Fund balance, end of month", "3,117.00"],
    ["Total liabilities and fund balance", "3,150.00"],
    "In balance",
  ]);

  // 5. The income statement against the budget.
  const incomeHead: Line[] = [
    ["Account", "Month", "Year to date", "Annual budget"],
    ["Actual", "Budget", "Difference", "Actual", "Budget", "Difference"],
  ];
  const assessments = [
    "480.00",
    "500.00",
    "-20.00",
    "960.00",
    "1,000.00",
    "-40.00",
    "6,000.00",
  ];
  const reserveAssessments = [
    "120.00",
    "120.00",
    "",
    "240.00",
    "240.00",
    "",
    "1,440.00",
  ];
  const unbudgeted = (cents: string) => [
    cents,
    "",
    cents,
    cents,
    "",
    cents,
    "",
  ];
  expect(whole(region("Income statement against the budget"))).toEqual([
    "Income statement against the budget",
    "Fiscal year 2025-01 to 2025-12",
    "Operating fund",
    ...incomeHead,
    ["Assessments", ...assessments],
    ["Total revenue", ...assessments],
    [
      "Landscaping",
      "12.00",
      "50.00",
      "-38.00",
      "52.00",
      "100.00",
      "-48.00",
      "600.00",
    ],
    ["Pool", ...unbudgeted("17.00")],
    ["Janitorial", ...EMPTY],
    ["Pest control", ...EMPTY],
    ["Plumbing", ...unbudgeted("33.00")],
    ["Electrical", ...EMPTY],
    ["Heating and cooling", ...EMPTY],
    ["General repairs", ...EMPTY],
    ["Tree service", ...EMPTY],
    ["Bank fees", ...EMPTY],
    [
      "Total expenses",
      "62.00",
      "50.00",
      "12.00",
      "102.00",
      "100.00",
      "2.00",
      "600.00",
    ],
    [
      "Net income",
      "418.00",
      "450.00",
      "-32.00",
      "858.00",
      "900.00",
      "-42.00",
      "5,400.00",
    ],
    "Reserve fund",
    ...incomeHead,
    ["Reserve assessments", ...reserveAssessments],
    ["Interest income", ...EMPTY],
    ["Total revenue", ...reserveAssessments],
    [
      "Roofing",
      "90.00",
      "100.00",
      "-10.00",
      "90.00",
      "200.00",
      "-110.00",
      "1,200.00",
    ],
    ["Painting", ...unbudgeted("33.00")],
    ["Paving", ...EMPTY],
    [
      "Total expenses",
      "123.00",
      "100.00",
      "23.00",
      "123.00",
      "200.00",
      "-77.00",
      "1,200.00",
    ],
    [
      "Net income",
      "-3.00",
      "20.00",
      "-23.00",
      "117.00",
      "40.00",
      "77.00",
      "240.00",
    ],
  ]);

  // 6. Owners who owe: the one unit that owes, with no "Credit" column,
  // and what the unit in credit has paid ahead in one line.
  expect(whole(region("Owners who owe"))).toEqual([
    "Owners who owe",
    "As of 2025-02-28",
    "Units that owe: 1. Units in credit: 1.",
    ["Unit", ...AGES, "Owed"],
    ["101", "250.00", "", "", "", "250.00"],
    ["Total", "250.00", "", "", "", "250.00"],
    "Paid ahead by units in credit: 450.00",
    "Agrees with the books",
  ]);
  expect(
    within(region("Owners who owe"))
      .getByRole("table")
      .getAttribute("aria-label"),
  ).toBe("Owners' balances by age");

  // 7. Unpaid bills, fund by fund.
  expect(whole(region("Unpaid bills"))).toEqual([
    "Unpaid bills",
    "As of 2025-02-28",
    "Operating fund",
    ["Vendor", ...AGES, "Owed"],
    ["Alpha Plumbing", "8.00", "", "", "", "8.00"],
    ["Beta Services", "12.00", "", "", "", "12.00"],
    ["Total", "20.00", "", "", "", "20.00"],
    "Agrees with the books",
    "Reserve fund",
    ["Vendor", ...AGES, "Owed"],
    ["Beta Services", "33.00", "", "", "", "33.00"],
    ["Total", "33.00", "", "", "", "33.00"],
    "Agrees with the books",
  ]);

  // 8. Bank reconciliations: each account's name, its fund, four amounts
  // with a zero written out, "In balance", and who reconciled it and when.
  expect(whole(region("Bank reconciliations"))).toEqual([
    "Bank reconciliations",
    "Operating account",
    "Fund: Operating fund",
    ["Statement closing balance", "6,268.00"],
    ["Deposits in transit", "50.00"],
    ["Outstanding payments", "0.00"],
    ["Books' balance", "6,318.00"],
    "In balance",
    "Reconciled on 2025-03-04 by admin@alder.example.com",
    "Reserve account",
    "Fund: Reserve fund",
    ["Statement closing balance", "3,000.00"],
    ["Deposits in transit", "0.00"],
    ["Outstanding payments", "90.00"],
    ["Books' balance", "2,910.00"],
    "In balance",
    "Reconciled on 2025-03-04 by The system",
  ]);
  const bank = within(region("Bank reconciliations"));
  expect(
    bank.getAllByRole("heading", { level: 3 }).map((h3) => h3.textContent),
  ).toEqual(["Operating account", "Reserve account"]);
  expect(
    bank.getAllByRole("table").map((table) => table.getAttribute("aria-label")),
  ).toEqual(["Operating account", "Reserve account"]);

  // 9. Payments made: seven columns, a check's number as its digits, and
  // a line for each fund and one for all.
  expect(whole(region("Payments made"))).toEqual([
    "Payments made",
    [
      "Date",
      "Vendor",
      "Invoice",
      "Fund",
      "Method",
      "Number or reference",
      "Amount",
    ],
    [
      "2025-02-15",
      "Alder Landscaping",
      "AL-100",
      "Operating fund",
      "Check",
      "1002",
      "17.00",
    ],
    [
      "2025-02-15",
      "Alder Landscaping",
      "AL-200",
      "Operating fund",
      "Bank transfer",
      "ACH-FEB-1",
      "25.00",
    ],
    [
      "2025-02-15",
      "Zeta Roofing",
      "ZR-001",
      "Reserve fund",
      "Check",
      "2001",
      "90.00",
    ],
    "Operating fund: 2 payments, 42.00",
    "Reserve fund: 1 payment, 90.00",
    "All funds: 3 payments, 132.00",
  ]);
  expect(
    within(region("Payments made"))
      .getByRole("table")
      .getAttribute("aria-label"),
  ).toBe("Payments made");

  // Nothing on the page says anything is wrong, and it was read once.
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toEqual([`GET /api/board-packets/${packet.id}`]);
  // The cover and the eight sections are the whole page under the Print
  // button.
  expect(Array.from(outer.children).map((child) => child.tagName)).toEqual([
    "P",
    "BUTTON",
    "HEADER",
    ...SECTIONS.map(() => "SECTION"),
  ]);
});

// A note is text. Markup in it is shown as it was typed, line break
// included, and creates no element.
test("shows a note as text, and no note section without one", async () => {
  const marked = sample();
  marked.note = '<b>bold</b>\n<script>alert("x")</script> & <i>more</i>';
  const first = renderPacket(marked);
  await loaded();
  const note = region("Manager's note").querySelector(".packet-note");
  expect(note?.textContent).toBe(marked.note);
  expect(note?.textContent).toContain("\n");
  expect(note?.children).toHaveLength(0);
  for (const tag of ["b", "i", "script"]) {
    expect(first.container.querySelector(tag)).toBeNull();
  }
  expect(first.container.querySelectorAll(".packet-note")).toHaveLength(1);
  expect(sectionHeadings()).toEqual(SECTIONS);
  first.unmount();
  queryClient.clear();

  // With no note the section is not there, and the other seven follow the
  // cover in order.
  const bare = sample();
  bare.note = null;
  const second = renderPacket(bare);
  await loaded();
  expect(sectionHeadings()).toEqual(SECTIONS.slice(1));
  expect(screen.queryByRole("region", { name: "Manager's note" })).toBeNull();
  expect(screen.queryByText("Manager's note")).toBeNull();
  expect(second.container.querySelector(".packet-note")).toBeNull();
  expect(cover().nextElementSibling).toBe(region("Summary"));
});

// The cover: the month in words, the UTC day, the maker, the company's
// name, the version, and the line about a newer version only when there
// is one.
test("the cover names the month, the day, the maker, the company and the version", async () => {
  // The latest version: no line about a newer one.
  const latest = sample();
  latest.version = 2;
  latest.latest_version = 2;
  latest.latest_id = latest.id;
  const first = renderPacket(latest);
  await loaded();
  expect(whole(cover())).toEqual([
    "Abbott Townhomes",
    "Board packet",
    "February 2025",
    "Prepared on 2025-03-05 by manager@alder.example.com",
    "Alder Management",
    "Version 2 of 2",
  ]);
  expect(
    screen.queryByText("A newer version of this packet exists.", {
      exact: false,
    }),
  ).toBeNull();
  expect(
    screen.queryByRole("link", { name: "Open the latest version" }),
  ).toBeNull();
  expect(first.container.querySelector(".newer-version")).toBeNull();
  first.unmount();
  queryClient.clear();

  // Made by an agent, at the first moment of a UTC day, for December, by a
  // staff member of another company; the name on the cover is the one the
  // content saved, whatever the association is called today.
  const other = sample();
  other.made_by = {
    type: "agent",
    id: "01960000-0000-7000-8000-000000000003",
    label: null,
  };
  other.made_at = "2026-01-01T00:00:00.000000Z";
  other.period = {
    label: "2025-12",
    first_day: "2025-12-01",
    last_day: "2025-12-31",
    closed_at: "2026-01-01T00:00:00.000000Z",
  };
  other.association.name = "Renamed Since";
  other.version = 3;
  other.latest_version = 12;
  const birch: StaffUser = {
    ...ADMIN,
    company: { id: ADMIN.company.id, name: "Birch Management" },
  };
  const second = renderPacket(other, birch);
  await loaded();
  expect(whole(cover())).toEqual([
    "Abbott Townhomes",
    "Board packet",
    "December 2025",
    "Prepared on 2026-01-01 by An agent",
    "Birch Management",
    "Version 3 of 12",
    "A newer version of this packet exists. Open the latest version",
  ]);
  second.unmount();
  queryClient.clear();

  // Made by the system actor.
  const system = sample();
  system.made_by = { type: "system", id: null, label: null };
  renderPacket(system);
  await loaded();
  expect(whole(cover())[3]).toBe("Prepared on 2025-03-05 by The system");
});

// The summary: a column for each fund; a negative result with a minus
// sign; an empty cell for a budget that is missing; a count of 0 as 0 and
// an amount of zero as 0.00.
test("the summary writes a loss, a missing budget and zeros as they are", async () => {
  const packet = sample();
  packet.content.summary = {
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        cash_cents: 0,
        net_income_month_cents: -123456,
        net_income_ytd_cents: -5,
        budget_net_ytd_cents: null,
        fund_balance_cents: -100,
      },
      {
        code: "reserve",
        name: "Reserve fund",
        cash_cents: 104803491,
        net_income_month_cents: 0,
        net_income_ytd_cents: 0,
        budget_net_ytd_cents: null,
        fund_balance_cents: 0,
      },
      {
        code: "special",
        name: "Special fund",
        cash_cents: 1,
        net_income_month_cents: 2,
        net_income_ytd_cents: 3,
        budget_net_ytd_cents: 0,
        fund_balance_cents: 4,
      },
    ],
    owners: {
      units_owing: 0,
      owed_cents: 0,
      over_90_cents: 0,
      units_in_credit: 0,
      prepaid_cents: 0,
    },
    vendors: { vendors_owed: 0, owed_cents: 0, over_90_cents: 0 },
    payments: { count: 0, total_cents: 0 },
    bank: { accounts: 0 },
  };
  renderPacket(packet);
  await loaded();
  expect(whole(region("Summary"))).toEqual([
    "Summary",
    ["", "Operating fund", "Reserve fund", "Special fund"],
    ["Cash", "0.00", "1,048,034.91", "0.01"],
    ["Result of the month", "-1,234.56", "0.00", "0.02"],
    ["Result of the year so far", "-0.05", "0.00", "0.03"],
    // No budget is an empty cell; a budget of zero is written out.
    ["Budgeted result of the year so far", "", "", "0.00"],
    ["Fund balance", "-1.00", "0.00", "0.04"],
    ["Units that owe", "0"],
    ["Owed by owners", "0.00"],
    ["Owed by owners over 90 days", "0.00"],
    ["Units in credit", "0"],
    ["Paid ahead by owners", "0.00"],
    ["Vendors owed", "0"],
    ["Owed to vendors", "0.00"],
    ["Owed to vendors over 90 days", "0.00"],
    ["Payments made", "0"],
    ["Total of payments", "0.00"],
    ["Bank accounts reconciled", "0"],
  ]);
});

type OwnersByAge = Packet["content"]["receivables_aging"];

/** One unit of owners' balances by age, owing in the first column. */
function unit(label: string, owed: number, prepaid: number) {
  return {
    unit: { id: `01960000-0000-7000-8000-0000000d0${label}`, label },
    days_0_30_cents: owed,
    days_31_60_cents: 0,
    days_61_90_cents: 0,
    days_over_90_cents: 0,
    owed_cents: owed,
    prepaid_cents: prepaid,
  };
}

/** The sample with these units, and totals and control accounts to match
 * unless a test names another prepaid account. */
function withUnits(
  items: OwnersByAge["items"],
  prepaidAccount?: number,
): Packet {
  const packet = sample();
  const owed = items.reduce((sum, item) => sum + item.owed_cents, 0);
  const prepaid = items.reduce((sum, item) => sum + item.prepaid_cents, 0);
  packet.content.receivables_aging = {
    ...packet.content.receivables_aging,
    items,
    totals: {
      days_0_30_cents: owed,
      days_31_60_cents: 0,
      days_61_90_cents: 0,
      days_over_90_cents: 0,
      owed_cents: owed,
      prepaid_cents: prepaid,
    },
    units_owing: items.filter((item) => item.owed_cents > 0).length,
    units_in_credit: items.filter((item) => item.prepaid_cents > 0).length,
    receivable_account_cents: owed,
    prepaid_account_cents: prepaidAccount ?? prepaid,
  };
  return packet;
}

// "Owners who owe" lists the units that owe and no other, with no "Credit"
// column, and says what was paid ahead only when a unit is in credit.
test.each([
  [
    "no unit owes and one is in credit",
    withUnits([unit("101", 0, 45000), unit("102", 0, 6697100)]),
    [
      "Owners who owe",
      "As of 2025-02-28",
      "Units that owe: 0. Units in credit: 2.",
      "No unit owes.",
      "Paid ahead by units in credit: 67,421.00",
      "Agrees with the books",
    ],
  ],
  [
    "units owe and none is in credit",
    withUnits([unit("101", 34700, 0), unit("103", 100, 0)]),
    [
      "Owners who owe",
      "As of 2025-02-28",
      "Units that owe: 2. Units in credit: 0.",
      ["Unit", ...AGES, "Owed"],
      ["101", "347.00", "", "", "", "347.00"],
      ["103", "1.00", "", "", "", "1.00"],
      ["Total", "348.00", "", "", "", "348.00"],
      "Agrees with the books",
    ],
  ],
  [
    "no unit owes and none is in credit",
    withUnits([]),
    [
      "Owners who owe",
      "As of 2025-02-28",
      "Units that owe: 0. Units in credit: 0.",
      "No unit owes.",
      "Agrees with the books",
    ],
  ],
  [
    "a unit owes and is in credit at once, beside units in credit only",
    withUnits([
      unit("101", 0, 500),
      unit("102", 25000, 700),
      unit("103", 0, 900),
    ]),
    [
      "Owners who owe",
      "As of 2025-02-28",
      "Units that owe: 1. Units in credit: 3.",
      ["Unit", ...AGES, "Owed"],
      ["102", "250.00", "", "", "", "250.00"],
      ["Total", "250.00", "", "", "", "250.00"],
      "Paid ahead by units in credit: 21.00",
      "Agrees with the books",
    ],
  ],
  [
    "the total paid ahead is not the prepaid account",
    withUnits([unit("101", 0, 45000)], 44999),
    [
      "Owners who owe",
      "As of 2025-02-28",
      "Units that owe: 0. Units in credit: 1.",
      "No unit owes.",
      "Paid ahead by units in credit: 450.00",
      "Does not agree with the books",
    ],
  ],
])("owners who owe, when %s", async (_name, packet, lines) => {
  renderPacket(packet);
  await loaded();
  const owners = region("Owners who owe");
  expect(whole(owners)).toEqual(lines);
  expect(within(owners).queryByText("Credit")).toBeNull();
  // The line about what was paid ahead stands before the verdict.
  const last = owners.lastElementChild;
  expect(last?.textContent).toBe(lines[lines.length - 1]);
  expect(last?.textContent).toContain("with the books");
  expect(within(owners).queryAllByRole("alert")).toHaveLength(
    lines.includes("Does not agree with the books") ? 1 : 0,
  );
});

// Without the packet's setting the shared component shows what the
// statements page showed while it drew this table: every unit that owes or
// is in credit, the "Credit" column, and no line about what was paid ahead.
// Since `u6` that page draws tables of its own, from `statementSheets.tsx`.
test("without the setting, owners' balances by age are as the statements page shows them", () => {
  const data = withUnits([
    unit("101", 34700, 0),
    unit("102", 0, 45000),
    unit("103", 25000, 700),
  ]).content.receivables_aging;
  const first = render(<Receivables data={data} />);
  expect(whole(first.container)).toEqual([
    "As of 2025-02-28",
    "Units that owe: 2. Units in credit: 2.",
    ["Unit", ...AGES, "Owed", "Credit"],
    ["101", "347.00", "", "", "", "347.00", ""],
    ["102", "", "", "", "", "", "450.00"],
    ["103", "250.00", "", "", "", "250.00", "7.00"],
    ["Total", "597.00", "", "", "", "597.00", "457.00"],
    "Agrees with the books",
  ]);
  first.unmount();

  // With no unit at all, the words the statements page has for it too.
  const none = render(
    <Receivables data={withUnits([]).content.receivables_aging} />,
  );
  expect(whole(none.container)).toEqual([
    "As of 2025-02-28",
    "Units that owe: 0. Units in credit: 0.",
    "No unit owes and none is in credit.",
    "Agrees with the books",
  ]);
  none.unmount();

  // Only units in credit: without the setting they are still listed.
  const credit = render(
    <Receivables
      data={withUnits([unit("102", 0, 45000)]).content.receivables_aging}
    />,
  );
  expect(whole(credit.container)).toEqual([
    "As of 2025-02-28",
    "Units that owe: 0. Units in credit: 1.",
    ["Unit", ...AGES, "Owed", "Credit"],
    ["102", "", "", "", "", "", "450.00"],
    ["Total", "", "", "", "", "", "450.00"],
    "Agrees with the books",
  ]);
});

// With no bank account and no payment each of the two sections holds its
// one line; with one fund paying, its line and the line for all.
test("bank reconciliations and payments made, with none and with one", async () => {
  const none = sample();
  none.content.bank_accounts = [];
  none.content.payments = [];
  const first = renderPacket(none);
  await loaded();
  expect(whole(region("Bank reconciliations"))).toEqual([
    "Bank reconciliations",
    "This association has no bank account.",
  ]);
  expect(whole(region("Payments made"))).toEqual([
    "Payments made",
    "No payment was made in the month.",
  ]);
  expect(within(region("Payments made")).queryByRole("table")).toBeNull();
  expect(sectionHeadings()).toEqual(SECTIONS);
  first.unmount();
  queryClient.clear();

  // One payment, by the reserve fund: its line reads "1 payment", and the
  // line for all funds shows as well. The funds' lines are in fund code
  // order, whatever order the payments are in.
  const one = sample();
  const [check, transfer, reserve] = one.content.payments;
  if (!check || !transfer || !reserve) {
    throw new Error("the sample has three payments");
  }
  one.content.payments = [reserve];
  const second = renderPacket(one);
  await loaded();
  expect(whole(region("Payments made")).slice(2)).toEqual([
    [
      "2025-02-15",
      "Zeta Roofing",
      "ZR-001",
      "Reserve fund",
      "Check",
      "2001",
      "90.00",
    ],
    "Reserve fund: 1 payment, 90.00",
    "All funds: 1 payment, 90.00",
  ]);
  second.unmount();
  queryClient.clear();

  const mixed = sample();
  mixed.content.payments = [
    reserve,
    { ...check, check_number: 1234567 },
    { ...transfer, amount_cents: 5772541 },
    { ...reserve, invoice_number: "ZR-002", amount_cents: 509241 },
  ];
  renderPacket(mixed);
  await loaded();
  const lines = whole(region("Payments made"));
  expect(lines.slice(-3)).toEqual([
    "Operating fund: 2 payments, 57,742.41",
    "Reserve fund: 2 payments, 5,182.41",
    "All funds: 4 payments, 62,924.82",
  ]);
  // A check's number is its digits, with no separator.
  expect(lines[3]).toEqual([
    "2025-02-15",
    "Alder Landscaping",
    "AL-100",
    "Operating fund",
    "Check",
    "1234567",
    "17.00",
  ]);
});

/** The page with no packet to show: its heading, the two links, and one
 * more element, which says what is the matter. */
function withoutPacket(container: HTMLElement): Element {
  const outer = container.firstElementChild as HTMLElement;
  expect(outer.className).toBe("board-packet");
  expect(Array.from(outer.children).map((child) => child.tagName)).toEqual([
    "H1",
    "P",
    "P",
  ]);
  expect(outer.children[0]?.textContent).toBe("Board packet");
  expect(outer.children[1]?.className).toBe("page-links");
  expect(
    Array.from(outer.children[1]?.querySelectorAll("a") ?? []).map((link) => [
      link.textContent,
      link.getAttribute("href"),
    ]),
  ).toEqual([
    // The one link, back to the packet's list, and no other.
    ["Board packets", PACKETS],
  ]);
  expect(screen.queryByRole("button", { name: "Print" })).toBeNull();
  expect(screen.queryByRole("region")).toBeNull();
  return outer.children[2] as Element;
}

// While the packet is being read the page says so, under its heading and
// its two links, and shows nothing else.
test("shows the loading text until the packet arrives", async () => {
  const packet = sample();
  let answer: ((response: Response) => void) | undefined;
  stubFetch({
    [`GET /api/board-packets/${packet.id}`]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const { container } = renderAt(
    `${PACKETS}/${packet.id}`,
    <Routes>
      <Route
        path="/associations/:associationId/board-packets/:packetId"
        element={<BoardPacket />}
      />
    </Routes>,
  );
  expect(withoutPacket(container).textContent).toBe("Loading packet…");
  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(withoutPacket(container).textContent).toBe("Loading packet…");
  answer?.(json(200, packet));
  await loaded();
  expect(screen.queryByText("Loading packet…")).toBeNull();
  expect(screen.queryByRole("heading", { name: "Board packet" })).toBeNull();
});

// A read that failed, and the endpoint's 500, are said as a failure with a
// button that reads again.
test.each([
  ["the read fails", () => Promise.reject(new TypeError("Failed to fetch"))],
  ["the endpoint answers 500", () => json(500, { detail: "figure too large" })],
  ["the endpoint answers 403", () => json(403, { detail: "forbidden" })],
])("says the packet could not be loaded when %s", async (_name, failure) => {
  const packet = sample();
  let fails = true;
  const { seen } = stubFetch({
    [`GET /api/board-packets/${packet.id}`]: () =>
      fails ? failure() : json(200, packet),
  });
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const { container } = renderAt(
    `${PACKETS}/${packet.id}`,
    <Routes>
      <Route
        path="/associations/:associationId/board-packets/:packetId"
        element={<BoardPacket />}
      />
    </Routes>,
  );
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the packet. Try again");
  expect(withoutPacket(container)).toBe(alert);
  expect(screen.queryByText("No such packet.")).toBeNull();

  fails = false;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  await loaded();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toHaveLength(2);
});

// A packet that does not exist, and a packet of another association than
// the address names, are no such packet.
test("says there is no such packet for a 404 and for another association's packet", async () => {
  const packet = sample();
  stubFetch({
    [`GET /api/board-packets/${packet.id}`]: () =>
      json(404, { detail: "not found" }),
  });
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const routes = (
    <Routes>
      <Route
        path="/associations/:associationId/board-packets/:packetId"
        element={<BoardPacket />}
      />
    </Routes>
  );
  const first = renderAt(`${PACKETS}/${packet.id}`, routes);
  expect(await screen.findByText("No such packet.")).toBeTruthy();
  expect(withoutPacket(first.container).textContent).toBe("No such packet.");
  expect(screen.queryByRole("alert")).toBeNull();
  first.unmount();
  queryClient.clear();

  // The packet exists, and belongs to another association than the one
  // in the address: nothing of it is shown, and the links lead back to
  // the association the address names.
  const other = "01960000-0000-7000-8000-0000000000a2";
  const { container } = renderPacket(packet, ADMIN, other);
  expect(await screen.findByText("No such packet.")).toBeTruthy();
  const outer = container.firstElementChild as HTMLElement;
  expect(outer.className).toBe("board-packet");
  expect(Array.from(outer.children).map((child) => child.tagName)).toEqual([
    "H1",
    "P",
    "P",
  ]);
  expect(outer.children[0]?.textContent).toBe("Board packet");
  expect(
    within(outer)
      .getByRole("link", { name: "Board packets" })
      .getAttribute("href"),
  ).toBe(`/associations/${other}/board-packets`);
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();
  expect(screen.queryByRole("region")).toBeNull();
  expect(screen.queryByRole("button", { name: "Print" })).toBeNull();
});

// "Print" calls the browser's print.
test("the Print button calls window.print", async () => {
  const print = vi.fn();
  vi.stubGlobal("print", print);
  renderPacket(sample());
  await loaded();
  expect(print).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Print" }));
  expect(print).toHaveBeenCalledTimes(1);
  expect(print).toHaveBeenCalledWith();
});

// The small pieces of text both pages share.
test("packetText writes months, days, amounts, makers and methods, and names no Date", () => {
  // A month is written from the two numbers of its label and a list of
  // names, so that no time zone can move it: the file names no `Date`.
  expect(packetTextSource).toContain("monthInWords");
  expect(packetTextSource).not.toMatch(/\bDate\b/);
  expect(packetTextSource).not.toMatch(/Intl|toLocale/);

  const names = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
  ];
  names.forEach((name, index) => {
    const label = `2025-${String(index + 1).padStart(2, "0")}`;
    expect(monthInWords(label)).toBe(`${name} 2025`);
  });
  expect(monthInWords("2099-12")).toBe("December 2099");
  expect(monthInWords("2000-01")).toBe("January 2000");
  // What is not a month is left as it is.
  for (const label of ["2025-13", "2025-00", "2025-1", "2025", "", "x-02"]) {
    expect(monthInWords(label)).toBe(label);
  }

  // The UTC day of a time: its date as it is written, at either end of
  // the day.
  expect(utcDay("2025-03-05T23:59:59.999999Z")).toBe("2025-03-05");
  expect(utcDay("2025-03-05T00:00:00.000000Z")).toBe("2025-03-05");

  // A zero is written out; anything else as the money module writes it.
  expect(amountText(0)).toBe("0.00");
  expect(amountText(5)).toBe("0.05");
  expect(amountText(-30000)).toBe("-300.00");
  expect(amountText(6281782)).toBe("62,817.82");

  expect(
    makerText({ type: "staff", id: ADMIN.id, label: "manager1@example.com" }),
  ).toBe("manager1@example.com");
  expect(makerText({ type: "agent", id: ADMIN.id, label: null })).toBe(
    "An agent",
  );
  expect(makerText({ type: "system", id: null, label: null })).toBe(
    "The system",
  );
  expect(makerText({ type: "staff", id: ADMIN.id, label: null })).toBe(
    "A staff member",
  );
  // An agent and the system are named by their kind, whatever else the
  // answer holds.
  expect(
    makerText({ type: "agent", id: ADMIN.id, label: "x@example.com" }),
  ).toBe("An agent");

  // The same five for what a packet's content saved of a person, which
  // holds an email (docs/specs/n1-names-and-records.md): the function is
  // the maker's as it was, to the letter.
  expect(
    savedActorText({
      type: "staff",
      id: ADMIN.id,
      email: "manager1@example.com",
    }),
  ).toBe("manager1@example.com");
  expect(savedActorText({ type: "agent", id: ADMIN.id, email: null })).toBe(
    "An agent",
  );
  expect(savedActorText({ type: "system", id: null, email: null })).toBe(
    "The system",
  );
  expect(savedActorText({ type: "staff", id: ADMIN.id, email: null })).toBe(
    "A staff member",
  );
  expect(
    savedActorText({ type: "agent", id: ADMIN.id, email: "x@example.com" }),
  ).toBe("An agent");

  expect(methodText("check")).toBe("Check");
  expect(methodText("ach")).toBe("Bank transfer");
});

// --- Names and records (docs/specs/n1-names-and-records.md) -----------------

/**
 * The digest of a text, by Node's own hash, reached as
 * `web/src/styles.test.ts` reaches it: the screens have no types of Node
 * and take no dependency for it.
 */
function digestOf(text: string): string {
  type Hash = { update(data: string): Hash; digest(encoding: "hex"): string };
  type Crypto = { createHash(name: "sha256"): Hash };
  const node = globalThis as unknown as {
    process: { getBuiltinModule(name: "node:crypto"): Crypto };
  };
  return node.process
    .getBuiltinModule("node:crypto")
    .createHash("sha256")
    .update(text)
    .digest("hex");
}

/** The lines of the section of the bank reconciliations that say who
 * reconciled an account. */
function reconcilerLines(): string[] {
  return whole(region("Bank reconciliations")).filter(
    (line): line is string =>
      typeof line === "string" && line.startsWith("Reconciled on"),
  );
}

// protects=N1-42 and N1-13, a packet: its cover shows the maker's label as the answer sends it, the name where the person has one, "A staff member" where a staff member has no label, and the line of each bank account shows who reconciled it as the packet's content saved it, an email address, whatever that person is called on the day the packet is opened;
// fails_when=the cover reads the maker's `email` and so shows nothing of a name, a staff member with no label reads as nothing or as an agent, the reconciler's line is drawn by the maker's function and so reads "A staff member" for a content that holds an email, the reconciler's line shows the label of today where the content saved an address, or a name is set as HTML;
// no_claim=requests are stubbed: that the server sends the label of the day the packet is opened, and leaves the content as it was saved, is the server tests'; nothing is laid out.
test("the cover shows the maker's label, and a reconciler reads as the content saved", async () => {
  // The maker has a name. The first bank account of the sample was
  // reconciled by the staff member whose id the maker has here: the cover
  // reads the name the answer sends, and the reconciler's line the address
  // the content saved.
  const named = sample();
  const [operating, reserve] = named.content.bank_accounts;
  if (!operating || !reserve) {
    throw new Error("the sample has two bank accounts");
  }
  expect(operating.reconciliation.by).toEqual({
    type: "staff",
    id: ADMIN.id,
    email: "admin@alder.example.com",
  });
  named.made_by = { type: "staff", id: ADMIN.id, label: "Morgan Ellery" };
  const first = renderPacket(named);
  await loaded();
  expect(whole(cover())[3]).toBe("Prepared on 2025-03-05 by Morgan Ellery");
  expect(reconcilerLines()).toEqual([
    "Reconciled on 2025-03-04 by admin@alder.example.com",
    "Reconciled on 2025-03-04 by The system",
  ]);
  // The address stands on that one line of the page and nowhere else: the
  // cover shows the label alone.
  expect(cover().textContent).not.toContain("@");
  first.unmount();
  queryClient.clear();

  // A staff member whose row the server did not find has no label, and a
  // content that saved an agent or a staff member with no email reads so.
  const bare = sample();
  bare.made_by = { type: "staff", id: ADMIN.id, label: null };
  const [first_account, second_account] = bare.content.bank_accounts;
  if (!first_account || !second_account) {
    throw new Error("the sample has two bank accounts");
  }
  first_account.reconciliation.by = {
    type: "agent",
    id: "01960000-0000-7000-8000-000000000003",
    email: null,
  };
  second_account.reconciliation.by = {
    type: "staff",
    id: ADMIN.id,
    email: null,
  };
  const second = renderPacket(bare);
  await loaded();
  expect(whole(cover())[3]).toBe("Prepared on 2025-03-05 by A staff member");
  expect(reconcilerLines()).toEqual([
    "Reconciled on 2025-03-04 by An agent",
    "Reconciled on 2025-03-04 by A staff member",
  ]);
  second.unmount();
  queryClient.clear();

  // A name is text, whatever it holds.
  const marked = sample();
  marked.made_by = { type: "staff", id: ADMIN.id, label: "<b>Dana</b> W" };
  renderPacket(marked);
  await loaded();
  expect(whole(cover())[3]).toBe("Prepared on 2025-03-05 by <b>Dana</b> W");
  expect(cover().querySelector("b")).toBeNull();
});

// protects=N1-13, the sample: the tracked sample of a packet of content version 1 holds its maker by `label`, as a packet is now answered, and its `content` is to the character what it is on `main`: the digest below is the SHA-256 of `JSON.stringify` of the `content` of the file as `main` holds it, worked out before the maker's key was changed;
// fails_when=one character of the sample's `content` changes, a key of what the content saved of a reconciler among them, or the sample's maker still holds `email` or holds another name beside `type`, `id` and `label`;
// no_claim=the digest is of the content written out again by `JSON.stringify`, so white space of the file outside a text is not held; that the server answers a stored packet with this content is `server/packets/tests/test_api.py`'s.
test("the sample's content is what it was, and its maker is held by label", () => {
  const packet = sample();
  expect(digestOf(JSON.stringify(packet.content))).toBe(
    "3ef58011405e6162e917a2fb505577fb98ddf8519291c11377e4742f69633038",
  );
  expect(packet.made_by).toEqual({
    type: "staff",
    id: "01960000-0000-7000-8000-000000000002",
    label: "manager@alder.example.com",
  });
  // What the content saved of a person keeps its shape: an email, and no
  // label.
  expect(
    packet.content.bank_accounts.map((account) =>
      Object.keys(account.reconciliation.by),
    ),
  ).toEqual([
    ["type", "id", "email"],
    ["type", "id", "email"],
  ]);
});

import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, Route, Routes } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import * as times from "../times";
import { Associations } from "./Associations";
import { Bills } from "./Bills";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file.
vi.mock("../times", async (original) => ({
  ...(await original<typeof import("../times")>()),
  readersDay: () => "2026-12-15",
}));

type Bill = components["schemas"]["BillOut"];
type Summary = components["schemas"]["BillSummaryOut"];
type Cash = components["schemas"]["CashOut"];
type Role = StaffUser["role"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PAGE = `/associations/${ASSOCIATION_ID}/bills`;
const LIST_PATH = `/api/associations/${ASSOCIATION_ID}/bills`;
const LIST = `GET ${LIST_PATH}`;
const SUMMARY = `GET ${LIST_PATH}/summary`;
// The summary's request as `seen()` writes it, with its query: `on`, the
// file's fixed day, and nothing more.
const SUMMARY_ASKED = `${SUMMARY}?on=2026-12-15`;
const CASH_PATH = `/api/associations/${ASSOCIATION_ID}/cash`;
const CASH = `GET ${CASH_PATH}`;
const APPROVE_PATH = "/api/commands/approve_vendor_bill";
const PAY_PATH = "/api/commands/pay_vendor_bill";
const APPROVE = `POST ${APPROVE_PATH}`;
const PAY = `POST ${PAY_PATH}`;
// What the page asks when it opens: the bills that need a person, and the
// four figures beside them.
const WAITING = `${LIST}?status=waiting&limit=50&on=2026-12-15`;
// The day `readersDay` gives in this file: the day a mark of what is
// overdue is of, and the day the summary is asked with.
const TODAY = "2026-12-15";

const CHANGED = "This bill has changed. The list has been refreshed.";
const UNKNOWN = "The result is not known. The list has been refreshed.";
const NOT_SAVED = "Could not save. Try again.";
const NO_CASH = "The account does not hold enough cash on that date.";

const ROLES: Role[] = ["admin", "manager", "accountant", "read_only"];

/** A staff member with `role`, each with an id of their own. */
function staff(role: Role, number = ROLES.indexOf(role) + 1): StaffUser {
  return {
    ...ADMIN,
    id: `01960000-0000-7000-8000-00000000000${number}`,
    email: `${role}${number}@alder.example.com`,
    label: `${role}${number}@alder.example.com`,
    role,
  };
}

const BY_MANAGER = { type: "staff", id: staff("manager").id } as const;

function bill(
  number: number,
  status: Bill["status"],
  changes: Partial<Bill> = {},
): Bill {
  return {
    id: `01960000-0000-7000-8000-0000000000b${number}`,
    vendor: {
      id: "01960000-0000-7000-8000-0000000000c1",
      name: "Evergreen Landscaping",
      standing: null,
    },
    invoice_number: `LS-2025-00${number}`,
    invoice_date: "2025-01-20",
    // Thirty days after the invoice day, and nobody gave it: the default.
    due_date: "2025-02-19",
    due_stored: false,
    description: "January mowing",
    amount_cents: 1250000,
    account: { code: "6100", name: "Landscaping" },
    fund: "operating",
    status,
    approval:
      status === "open"
        ? null
        : {
            approved_on: "2025-02-01",
            by: { ...BY_MANAGER, email: "manager2@alder.example.com" },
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
    ...changes,
  };
}

const OPEN = bill(1, "open");
const APPROVED = bill(2, "approved");
const PAID = bill(3, "paid");

function page(items: Bill[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

/**
 * The four figures of an association that holds `bills`: the fourth is
 * the bills that wait whose due day is before the file's fixed day, as
 * the server counts what is overdue on the day it is handed.
 */
function summaryOf(bills: Bill[]): Summary {
  const figure = (items: Bill[]) => ({
    count: items.length,
    amount_cents: items.reduce((sum, item) => sum + item.amount_cents, 0),
  });
  const of = (status: Bill["status"]) =>
    figure(bills.filter((item) => item.status === status));
  const open = of("open");
  const approved = of("approved");
  return {
    open,
    approved,
    waiting: {
      count: open.count + approved.count,
      amount_cents: open.amount_cents + approved.amount_cents,
    },
    overdue: figure(
      bills.filter((item) => item.status !== "paid" && item.due_date < TODAY),
    ),
  };
}

/**
 * The page's two readings for the bills an association holds now: the
 * list, which gives the bills of the state asked for as the server does,
 * and the summary.
 */
function reads(current: () => Bill[]) {
  return {
    [LIST]: (request: Request) => {
      const status = new URL(request.url).searchParams.get("status");
      return json(
        200,
        page(
          current().filter(
            (item) =>
              status === null ||
              (status === "waiting"
                ? item.status !== "paid"
                : item.status === status),
          ),
        ),
      );
    },
    [SUMMARY]: () => json(200, summaryOf(current())),
  };
}

type Held = { balance: number; spare?: number; bank?: string | null };

/** What the cash accounts hold on the day a request asks about. */
function cashAnswer(
  request: Request,
  operating: Held,
  reserve: Held = { balance: 78442494, bank: "Reserve account" },
): Cash {
  const account = (
    fund: [string, string],
    cashAccount: [string, string],
    held: Held,
    number: number,
  ) => ({
    fund: { code: fund[0], name: fund[1] },
    account: { code: cashAccount[0], name: cashAccount[1] },
    bank_account:
      held.bank === null
        ? null
        : {
            id: `01960000-0000-7000-8000-0000000000f${number}`,
            name: held.bank ?? "Operating account",
          },
    balance_cents: held.balance,
    spare_cents: held.spare ?? held.balance,
  });
  return {
    on: new URL(request.url).searchParams.get("on") ?? "",
    accounts: [
      account(
        ["operating", "Operating fund"],
        ["1000", "Operating cash"],
        operating,
        1,
      ),
      account(
        ["reserve", "Reserve fund"],
        ["1500", "Reserve cash"],
        reserve,
        2,
      ),
    ],
  };
}

/** Cash enough for every bill of these tests, in both funds. */
const PLENTY = {
  [CASH]: (request: Request) =>
    json(200, cashAnswer(request, { balance: 26403293 })),
};

/** The page as a signed-in user sees it: the session App fills is set. */
function renderPage(user: StaffUser | null = ADMIN, path = PAGE) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <Routes>
      <Route path="/associations/:associationId/bills" element={<Bills />} />
    </Routes>,
  );
}

async function rowOf(item: Bill): Promise<HTMLElement> {
  const row = (await screen.findByText(item.invoice_number)).closest("tr");
  if (!row) {
    throw new Error(`no row for ${item.invoice_number}`);
  }
  return row;
}

function buttonsIn(scope: HTMLElement): string[] {
  return within(scope)
    .queryAllByRole("button")
    .map((button) => button.textContent ?? "");
}

function cellTexts(row: HTMLElement): string[] {
  return within(row)
    .getAllByRole("cell")
    .map((cell) => cell.textContent ?? "");
}

/** The words of the pill that is a row's status: the last of the row,
 * since the first can be the mark of its due day or of its vendor. */
function statusOf(row: HTMLElement): string {
  return Array.from(row.querySelectorAll(".pill")).at(-1)?.textContent ?? "";
}

/** The rows of the list, without its heading row. */
function listRows(): HTMLElement[] {
  const table = document.querySelector("table.bills");
  return table === null
    ? []
    : Array.from(table.querySelectorAll<HTMLElement>("tbody tr"));
}

/** The confirmation that is open. */
function confirmation(): HTMLElement {
  const section = document.querySelector("section.confirmation");
  if (!(section instanceof HTMLElement)) {
    throw new Error("no confirmation is open");
  }
  return section;
}

function isOpen(): boolean {
  return document.querySelector("section.confirmation") !== null;
}

/** The rows of the confirmation's table, the row of the total last. */
function confirmedRows(): string[][] {
  const table = confirmation().querySelector("table.confirmation-bills");
  return Array.from(
    table?.querySelectorAll("tbody tr, tfoot tr") ?? [],
    (row) =>
      Array.from(row.children, (cell) => {
        const field = cell.querySelector("input");
        return field === null ? (cell.textContent ?? "") : `[${field.value}]`;
      }),
  );
}

function setDate(label: string, value: string) {
  fireEvent.change(within(confirmation()).getByLabelText(label), {
    target: { value },
  });
}

async function press(scope: HTMLElement, name: string) {
  await userEvent.click(within(scope).getByRole("button", { name }));
}

/** Press a button of the confirmation that is open. */
async function confirm(name: string) {
  await press(confirmation(), name);
}

/**
 * Press Escape with the keyboard on the confirmation's heading, where it
 * is put when a confirmation opens. A key pressed while the keyboard is on
 * a field that has since been disabled reaches no listener and shows
 * nothing.
 */
async function pressEscape() {
  const heading = within(confirmation()).getByRole("heading", { level: 2 });
  heading.focus();
  expect(document.activeElement).toBe(heading);
  await userEvent.keyboard("{Escape}");
}

/** The cards of the cash accounts are shown: the balance was read. */
async function balanceShown() {
  await within(confirmation()).findAllByText(/^Balance in the books on /);
}

/**
 * Open the confirmation to pay one bill, unless one is open, and fill it
 * for a check dated `paidOn`.
 */
async function fillCheck(row: HTMLElement, paidOn: string, checkNumber = "") {
  if (!isOpen()) {
    await press(row, "Pay");
  }
  setDate("Paid on", paidOn);
  if (checkNumber !== "") {
    await userEvent.type(
      within(confirmation()).getByLabelText("Check number"),
      checkNumber,
    );
  }
  await balanceShown();
}

/** Tick every row that has a tick box and open the confirmation to pay. */
async function payAll(count: number) {
  await userEvent.click(screen.getByRole("checkbox", { name: "Choose all" }));
  await userEvent.click(
    screen.getByRole("button", { name: `Pay ${count} bills` }),
  );
}

type Sent = { idempotency_key: string; payload: Record<string, unknown> };

/** The body of every POST made to `path` so far, in order. */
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

/** The requests for the list, without those for the summary. */
function listRequests(seen: string[]): string[] {
  return seen.filter(
    (request) => request === LIST || request.startsWith(`${LIST}?`),
  );
}

function executed(result: unknown) {
  return json(200, {
    outcome: "executed",
    audit_id: "01960000-0000-7000-8000-0000000000d1",
    result,
  });
}

const PAID_RESULT = {
  payment_id: "01960000-0000-7000-8000-0000000000f1",
  entry_id: "01960000-0000-7000-8000-0000000000f2",
};
const APPROVED_RESULT = {
  approval_id: "01960000-0000-7000-8000-0000000000e1",
  approved_on: "2025-02-01",
};

function refusal(status: number, error_code: string) {
  return json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code,
    detail: error_code,
    audit_id: "01960000-0000-7000-8000-0000000000d1",
  });
}

function noAnswer(): never {
  throw new TypeError("Failed to fetch");
}

/** Long enough for a request that was going to be made to have been made. */
function settled(): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, 25);
  });
}

/** The id of the bill a command was sent for. */
async function billOf(request: Request): Promise<string> {
  const body = (await request.clone().json()) as Sent;
  return String(body.payload.bill_id);
}

// protects=a person sees only the actions their role may take, and a refusal is explained;
// fails_when=a button or a tick box shows to the wrong role or on the wrong status, a role is not told what it may not do, or a refusal shows no message;
// no_claim=requests are stubbed.
test("test_bills_page_actions", async () => {
  // Per role: the buttons on an open bill, on a bill the manager of these
  // tests approved, on one the system approved and on a paid one, whether
  // each of the four rows has a tick box, and the line above the list.
  const bySystem = bill(4, "approved", {
    approval: {
      approved_on: "2025-02-01",
      by: { type: "system", id: null, email: null },
    },
  });
  const listed = [OPEN, APPROVED, bySystem, PAID];
  const offered: Record<Role, string[][]> = {
    admin: [["Approve"], ["Pay"], ["Pay"], []],
    manager: [["Approve"], [], [], []],
    accountant: [["Approve"], ["Pay"], ["Pay"], []],
    read_only: [[], [], [], []],
  };
  const ticks: Record<Role, boolean[]> = {
    admin: [true, true, true, false],
    manager: [true, false, false, false],
    accountant: [true, true, true, false],
    read_only: [false, false, false, false],
  };
  const lines: Record<Role, string | null> = {
    admin: null,
    manager: "Your role can approve bills and cannot pay them.",
    accountant: null,
    read_only: "Your role cannot approve or pay bills.",
  };
  for (const role of ROLES) {
    stubFetch({
      [LIST]: () => json(200, page(listed)),
      [SUMMARY]: () => json(200, summaryOf(listed)),
    });
    const view = renderPage(staff(role));
    const rows = [
      await rowOf(OPEN),
      await rowOf(APPROVED),
      await rowOf(bySystem),
      await rowOf(PAID),
    ];
    expect(rows.map(buttonsIn), role).toEqual(offered[role]);
    // The last cell holds its button and no other word. A manager is told
    // by the line above the list, also on a bill they approved themselves.
    expect(
      rows.map((row) => row.lastElementChild?.textContent ?? ""),
      role,
    ).toEqual(offered[role].map((names) => names.join("")));
    expect(rows.map(statusOf)).toEqual([
      "To approve",
      "To pay",
      "To pay",
      "Paid",
    ]);
    expect(
      rows.map((row) => within(row).queryAllByRole("checkbox").length === 1),
      role,
    ).toEqual(ticks[role]);
    // The column of ticks is drawn for the roles that may approve.
    expect(
      screen.queryAllByRole("checkbox", { name: "Choose all" }),
    ).toHaveLength(role === "read_only" ? 0 : 1);
    expect(rows.map((row) => row.children.length)).toEqual(
      role === "read_only" ? [9, 9, 9, 9] : [10, 10, 10, 10],
    );
    const line = view.container.querySelector("p.bills-note");
    expect(line?.textContent ?? null, role).toBe(lines[role]);
    // No confirmation is open and nothing is said until a person acts.
    expect(screen.queryByRole("alert")).toBeNull();
    expect(isOpen()).toBe(false);
    expect(screen.queryByLabelText("Approved on")).toBeNull();
    expect(screen.queryByLabelText("Paid on")).toBeNull();
    view.unmount();
    queryClient.clear();
  }

  // Each refusal is explained in the confirmation it happened in. The last
  // column says whether the list is fetched again.
  const refusals: ["approve" | "pay", number, string, string, boolean][] = [
    [
      "pay",
      409,
      "same_person",
      "The person who approved a bill cannot pay it.",
      false,
    ],
    ["pay", 409, "insufficient_cash", NO_CASH, false],
    ["pay", 409, "period_closed", "That month is closed.", false],
    ["approve", 409, "period_closed", "That month is closed.", false],
    ["pay", 409, "no_period", "The books have no month for that date.", false],
    [
      "pay",
      409,
      "paid_before_approval",
      "A bill cannot be paid before the day it was approved.",
      false,
    ],
    [
      "approve",
      409,
      "approved_before_invoice",
      "A bill cannot be approved before its invoice date.",
      false,
    ],
    [
      "pay",
      409,
      "duplicate",
      "That check number or reference has already been used.",
      false,
    ],
    ["approve", 409, "already_approved", CHANGED, true],
    ["pay", 409, "already_paid", CHANGED, true],
    ["pay", 409, "not_approved", CHANGED, true],
    ["pay", 403, "forbidden", "Your role cannot do this.", false],
    ["approve", 403, "forbidden", "Your role cannot do this.", false],
    // Anything else.
    ["pay", 409, "amount_mismatch", NOT_SAVED, false],
    ["pay", 422, "validation_error", NOT_SAVED, false],
    ["pay", 404, "not_found", NOT_SAVED, false],
    ["approve", 500, "internal_error", NOT_SAVED, false],
    // A code of the table under any status but 409 is anything else too.
    ["pay", 500, "same_person", NOT_SAVED, false],
    ["approve", 422, "already_approved", NOT_SAVED, false],
  ];
  for (const [action, status, code, message, refetched] of refusals) {
    const { seen } = stubFetch({
      [LIST]: () => json(200, page([OPEN, APPROVED])),
      [SUMMARY]: () => json(200, summaryOf([OPEN, APPROVED])),
      ...PLENTY,
      [APPROVE]: () => refusal(status, code),
      [PAY]: () => refusal(status, code),
    });
    const view = renderPage();
    const row = await rowOf(action === "approve" ? OPEN : APPROVED);
    if (action === "approve") {
      await press(row, "Approve");
      await confirm("Record approval");
    } else {
      await fillCheck(row, "2025-02-05", "1001");
      await confirm("Record payment");
    }
    const alert = await within(confirmation()).findByRole("alert");
    expect(alert.textContent, code).toBe(message);
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    // The confirmation still holds the bill, for another try.
    expect(confirmedRows()).toHaveLength(2);
    await vi.waitFor(() =>
      expect(listRequests(seen()), code).toHaveLength(refetched ? 2 : 1),
    );
    // The figures are asked again whenever the list is, and only then.
    expect(
      seen().filter((request) => request === SUMMARY_ASKED),
      code,
    ).toHaveLength(refetched ? 2 : 1);
    view.unmount();
    queryClient.clear();
  }
});

// The table shows each bill's date, vendor, number, description, account,
// fund, amount and status, with money formatted from integer cents.
test("lists the bills with their fund, amount and status", async () => {
  const reserve: Bill = {
    ...bill(4, "paid"),
    invoice_date: "2025-02-10",
    due_date: "2025-03-12",
    description: "Roof repair",
    amount_cents: 90000000,
    account: { code: "7100", name: "Roofing" },
    fund: "reserve",
    vendor: {
      id: "01960000-0000-7000-8000-0000000000c2",
      name: "Summit Roofing",
      standing: null,
    },
  };
  const { seen } = stubFetch({
    [LIST]: () => json(200, page([reserve, OPEN, APPROVED])),
    [SUMMARY]: () => json(200, summaryOf([reserve, OPEN, APPROVED])),
  });
  const view = renderPage(staff("read_only"));

  expect(await screen.findByText("Summit Roofing")).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Bills" })).toBeTruthy();
  expect(
    screen.getAllByRole("columnheader").map((header) => header.textContent),
  ).toEqual([
    "Invoice date Due",
    "Vendor",
    "Invoice number",
    "Description",
    "Account",
    "Fund",
    "Amount",
    "Status",
    "Action",
  ]);
  const [, ...rows] = screen.getAllByRole("row");
  // The first cell of a bill holds its invoice day, its due day, its
  // terms and, for a bill that waits past its day, the mark.
  expect(rows.map((row) => cellTexts(row))).toEqual([
    [
      "Feb 10, 2025Mar 12, 2025Net 30, the default",
      "Summit Roofing",
      "LS-2025-004",
      "Roof repair",
      "7100 Roofing",
      "Reserve",
      "900,000.00",
      "Paid",
      "",
    ],
    [
      "Jan 20, 2025Feb 19, 2025Net 30, the defaultOverdue",
      "Evergreen Landscaping",
      "LS-2025-001",
      "January mowing",
      "6100 Landscaping",
      "Operating",
      "12,500.00",
      "To approve",
      "",
    ],
    [
      "Jan 20, 2025Feb 19, 2025Net 30, the defaultOverdue",
      "Evergreen Landscaping",
      "LS-2025-002",
      "January mowing",
      "6100 Landscaping",
      "Operating",
      "12,500.00",
      "To pay",
      "",
    ],
  ]);
  // The list is asked for the bills that need a person, and the four
  // figures beside it, with the same day.
  expect(seen()).toEqual([WAITING, SUMMARY_ASKED]);
  // The page has no line of links: Associations is in the side navigation
  // and Trial balance in the tabs. A row's one link is its vendor.
  expect(view.container.querySelector("p.page-links")).toBeNull();
  expect(screen.queryByRole("link", { name: "Associations" })).toBeNull();
  expect(screen.queryByRole("link", { name: "Trial balance" })).toBeNull();
  expect(
    screen.getAllByRole("link").map((link) => link.getAttribute("href")),
  ).toEqual([
    "/vendors/01960000-0000-7000-8000-0000000000c2",
    "/vendors/01960000-0000-7000-8000-0000000000c1",
    "/vendors/01960000-0000-7000-8000-0000000000c1",
  ]);
});

// The Status select sets ?status=, which is sent to the server; Load more
// appends the next page under the same status.
test("filters by status and appends the next page on Load more", async () => {
  const { seen } = stubFetch({
    [LIST]: (request) => {
      const query = new URL(request.url).searchParams;
      if (query.get("status") !== "approved") {
        return json(200, page([OPEN, APPROVED, PAID]));
      }
      return query.get("cursor") === "after-the-first"
        ? json(200, page([bill(5, "approved")]))
        : json(200, page([APPROVED], "after-the-first"));
    },
    [SUMMARY]: () => json(200, summaryOf([OPEN, APPROVED, PAID])),
  });
  renderPage();
  await rowOf(OPEN);
  const select = () => screen.getByLabelText("Status") as HTMLSelectElement;
  // With no status in the address the page shows the bills that need a
  // person, the first of five choices; All is the last.
  expect(select().value).toBe("");
  const options = within(select()).getAllByRole(
    "option",
  ) as HTMLOptionElement[];
  expect(options.map((option) => option.textContent)).toEqual([
    "Unpaid",
    "To approve",
    "To pay",
    "Paid",
    "All",
  ]);
  expect(options.map((option) => option.value)).toEqual([
    "",
    "open",
    "approved",
    "paid",
    "all",
  ]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();

  await userEvent.selectOptions(select(), "To pay");

  await rowOf(APPROVED);
  expect(screen.queryByText(OPEN.invoice_number)).toBeNull();
  expect(select().value).toBe("approved");
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  await rowOf(bill(5, "approved"));
  expect(listRows()).toHaveLength(2);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  // The figures are asked with the list, and not with a further page.
  expect(seen()).toEqual([
    WAITING,
    SUMMARY_ASKED,
    `${LIST}?status=approved&limit=50&on=2026-12-15`,
    SUMMARY_ASKED,
    `${LIST}?status=approved&limit=50&cursor=after-the-first&on=2026-12-15`,
  ]);

  // All: the list is asked for again, with no status.
  await userEvent.selectOptions(select(), "All");
  await rowOf(PAID);
  await vi.waitFor(() => expect(seen()).toHaveLength(7));
  expect(seen().slice(5)).toEqual([
    `${LIST}?limit=50&on=2026-12-15`,
    SUMMARY_ASKED,
  ]);
  expect(select().value).toBe("all");

  // And back to the bills that need a person: no status in the address.
  await userEvent.selectOptions(select(), "Unpaid");
  await vi.waitFor(() => expect(seen()).toHaveLength(9));
  expect(seen().slice(7)).toEqual([WAITING, SUMMARY_ASKED]);
  expect(select().value).toBe("");
});

// ?status= in the address picks the list; a value that is no choice is
// ignored and never sent.
test("uses ?status= only when it names a status", async () => {
  const { seen } = stubFetch({
    [LIST]: () => json(200, page([PAID])),
    [SUMMARY]: () => json(200, summaryOf([PAID])),
  });
  // What the address holds, what the field then shows, and what is asked.
  const cases: [string, string, string][] = [
    ["?status=paid", "paid", `${LIST}?status=paid&limit=50&on=2026-12-15`],
    ["?status=open", "open", `${LIST}?status=open&limit=50&on=2026-12-15`],
    [
      "?status=approved",
      "approved",
      `${LIST}?status=approved&limit=50&on=2026-12-15`,
    ],
    ["?status=all", "all", `${LIST}?limit=50&on=2026-12-15`],
    // No status, and what is no choice: the bills that need a person.
    ["", "", WAITING],
    ["?status=overdue", "", WAITING],
    ["?status=waiting", "", WAITING],
    ["?status=", "", WAITING],
  ];
  for (const [search, shown] of cases) {
    const view = renderPage(ADMIN, `${PAGE}${search}`);
    await rowOf(PAID);
    expect(
      (screen.getByLabelText("Status") as HTMLSelectElement).value,
      search,
    ).toBe(shown);
    view.unmount();
    queryClient.clear();
  }
  expect(listRequests(seen())).toEqual(cases.map(([, , asked]) => asked));
});

// While the list is on its way the page says so; no bill, no ledger and a
// failed request each get their own words.
test("shows loading, empty, no-ledger and error states", async () => {
  let answer: ((response: Response) => void) | undefined;
  let answerSummary: ((response: Response) => void) | undefined;
  stubFetch({
    [LIST]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
    [SUMMARY]: () =>
      new Promise<Response>((resolve) => {
        answerSummary = resolve;
      }),
  });
  const loading = renderPage();
  expect(screen.getByText("Loading bills…")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  await vi.waitFor(() => expect(answer).toBeDefined());
  await vi.waitFor(() => expect(answerSummary).toBeDefined());
  // The list alone shows nothing yet: the two are one load.
  answer?.(json(200, page([])));
  await settled();
  expect(screen.getByText("Loading bills…")).toBeTruthy();
  expect(screen.queryByLabelText("Status")).toBeNull();
  answerSummary?.(json(200, summaryOf([])));
  expect(await screen.findByText("No bills to show.")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  // The filter stays, so that another status can be chosen.
  expect(screen.getByLabelText("Status")).toBeTruthy();
  loading.unmount();
  queryClient.clear();

  stubFetch({
    [LIST]: () => json(404, { detail: "not found" }),
    [SUMMARY]: () => json(404, { detail: "not found" }),
  });
  const noLedger = renderPage();
  expect(
    await screen.findByText("This association has no ledger yet."),
  ).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByLabelText("Status")).toBeNull();
  expect(noLedger.container.querySelector(".bill-figures")).toBeNull();
  noLedger.unmount();
  queryClient.clear();

  const fetches = stubFetch({
    [LIST]: () => json(500, { detail: "Server error" }),
    [SUMMARY]: () => json(200, summaryOf([])),
  });
  const failed = renderPage();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load the bills.");
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByText("No bills to show.")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  await vi.waitFor(() => expect(listRequests(fetches.seen())).toHaveLength(2));
  failed.unmount();
  queryClient.clear();

  // A summary that fails is a failed load too, though the list came.
  let summaries = 0;
  const partly = stubFetch({
    [LIST]: () => json(200, page([OPEN])),
    [SUMMARY]: () => {
      summaries += 1;
      return summaries === 1
        ? json(500, { detail: "figure too large" })
        : json(200, summaryOf([OPEN]));
    },
  });
  renderPage();
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Could not load the bills.",
  );
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByText(OPEN.invoice_number)).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  await rowOf(OPEN);
  expect(partly.seen()).toEqual([
    WAITING,
    SUMMARY_ASKED,
    WAITING,
    SUMMARY_ASKED,
  ]);
});

// The confirmation to approve sends the date entered, and leaves
// approved_on out when the field is empty, so that the database dates the
// approval.
test("the approval form sends the date entered, or none", async () => {
  const { calls } = stubFetch({
    ...reads(() => [OPEN, bill(6, "open")]),
    [APPROVE]: () => refusal(409, "approved_before_invoice"),
  });
  renderPage(staff("manager"));

  await press(await rowOf(OPEN), "Approve");
  // The confirmation has one field, which may be left empty.
  const field = within(confirmation()).getByLabelText(
    "Approved on",
  ) as HTMLInputElement;
  expect([field.type, field.required, field.value]).toEqual([
    "date",
    false,
    "",
  ]);
  expect(buttonsIn(confirmation())).toEqual(["Record approval", "Cancel"]);
  setDate("Approved on", "2025-02-01");
  await confirm("Record approval");
  await within(confirmation()).findByRole("alert");
  await confirm("Cancel");

  await press(await rowOf(bill(6, "open")), "Approve");
  await confirm("Record approval");
  await within(confirmation()).findByRole("alert");

  const sent = await sentTo(calls, APPROVE_PATH);
  expect(sent.map((body) => body.payload)).toEqual([
    { bill_id: OPEN.id, approved_on: "2025-02-01" },
    { bill_id: bill(6, "open").id },
  ]);
  expect("approved_on" in (sent[1]?.payload ?? {})).toBe(false);
  expect(sent.every((body) => body.idempotency_key.length > 0)).toBe(true);
  expect(await sentTo(calls, PAY_PATH)).toEqual([]);
});

// Approving calls the command once and fetches the list again; the row then
// shows the bill approved and offers the next action.
test("approving calls the command once and refreshes the list", async () => {
  let bills = [OPEN, APPROVED];
  const { calls, seen } = stubFetch({
    ...reads(() => bills),
    [APPROVE]: () => {
      bills = [{ ...bill(1, "approved") }, APPROVED];
      return executed(APPROVED_RESULT);
    },
  });
  renderPage();

  await press(await rowOf(OPEN), "Approve");
  setDate("Approved on", "2025-02-01");
  await confirm("Record approval");

  await vi.waitFor(() => expect(isOpen()).toBe(false));
  const row = await rowOf(OPEN);
  expect(statusOf(row)).toBe("To pay");
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);
  expect(seen()).toEqual([
    WAITING,
    SUMMARY_ASKED,
    `POST ${APPROVE_PATH}`,
    WAITING,
    SUMMARY_ASKED,
  ]);
  // The confirmation is gone and nothing went wrong; the line above the
  // list says what was done, and an admin may now pay the bill.
  expect(screen.queryByLabelText("Approved on")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByRole("status").textContent).toBe("1 bill approved.");
  expect(buttonsIn(row)).toEqual(["Pay"]);
});

// While a command is on its way the confirmation's fields and buttons are
// disabled, and a form submitted again all the same sends nothing more.
test("a row sends one command at a time", async () => {
  let answer: ((response: Response) => void) | undefined;
  let bills = [OPEN];
  const { calls } = stubFetch({
    ...reads(() => bills),
    [APPROVE]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  renderPage();
  await press(await rowOf(OPEN), "Approve");
  const form = confirmation().querySelector("form") as HTMLFormElement;

  await confirm("Record approval");
  await vi.waitFor(() => expect(answer).toBeDefined());
  const buttons = within(confirmation()).getAllByRole(
    "button",
  ) as HTMLButtonElement[];
  expect(
    buttons.map((button) => [button.textContent, button.disabled]),
  ).toEqual([
    ["Record approval", true],
    ["Cancel", true],
  ]);
  expect(
    (within(confirmation()).getByLabelText("Approved on") as HTMLInputElement)
      .disabled,
  ).toBe(true);
  expect(within(confirmation()).getByText("Sending 1 of 1…")).toBeTruthy();
  fireEvent.submit(form);
  fireEvent.submit(form);
  await settled();
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);

  bills = [bill(1, "approved")];
  answer?.(executed(APPROVED_RESULT));
  await vi.waitFor(() => expect(isOpen()).toBe(false));
  const row = await rowOf(OPEN);
  expect(buttonsIn(row)).toEqual(["Pay"]);
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);
  expect((within(row).getByRole("button") as HTMLButtonElement).disabled).toBe(
    false,
  );
});

// The confirmation to pay one bill sends the bill's own amount, the date,
// and the field of the method chosen and not the other's.
test("the pay form sends the amount, the date and the method's field", async () => {
  const second = bill(7, "approved", { amount_cents: 4100 });
  const { calls } = stubFetch({
    ...reads(() => [APPROVED, second]),
    ...PLENTY,
    [PAY]: () => refusal(409, "insufficient_cash"),
  });
  renderPage(staff("accountant"));

  await press(await rowOf(APPROVED), "Pay");
  // Paid on is required and has no default; a check is the first method.
  const paidOn = within(confirmation()).getByLabelText(
    "Paid on",
  ) as HTMLInputElement;
  expect([paidOn.type, paidOn.required, paidOn.value]).toEqual([
    "date",
    true,
    "",
  ]);
  expect(
    within(within(confirmation()).getByLabelText("Method"))
      .getAllByRole("option")
      .map((option) => option.textContent),
  ).toEqual(["Check", "Bank transfer"]);
  expect(within(confirmation()).queryByLabelText("Reference")).toBeNull();
  expect(buttonsIn(confirmation())).toEqual(["Record payment", "Cancel"]);
  await fillCheck(await rowOf(APPROVED), "2025-02-05", "1001");
  await confirm("Record payment");
  await within(confirmation()).findByRole("alert");
  await confirm("Cancel");

  await press(await rowOf(second), "Pay");
  setDate("Paid on", "2025-02-06");
  await userEvent.selectOptions(
    within(confirmation()).getByLabelText("Method"),
    "Bank transfer",
  );
  expect(within(confirmation()).queryByLabelText("Check number")).toBeNull();
  await userEvent.type(
    within(confirmation()).getByLabelText("Reference"),
    " ACH-2025-0206 ",
  );
  await balanceShown();
  await confirm("Record payment");
  await within(confirmation()).findByRole("alert");

  const sent = await sentTo(calls, PAY_PATH);
  expect(sent.map((body) => body.payload)).toEqual([
    {
      bill_id: APPROVED.id,
      paid_date: "2025-02-05",
      amount_cents: 1250000,
      method: "check",
      check_number: 1001,
    },
    {
      bill_id: second.id,
      paid_date: "2025-02-06",
      amount_cents: 4100,
      method: "ach",
      reference: "ACH-2025-0206",
    },
  ]);
});

// A confirmation to pay with no date sends nothing, and Cancel closes a
// confirmation without a command.
test("an incomplete pay form sends nothing, and Cancel closes the form", async () => {
  const { seen } = stubFetch({
    ...reads(() => [OPEN, APPROVED]),
    ...PLENTY,
  });
  renderPage();

  await press(await rowOf(APPROVED), "Pay");
  // With no day the button is disabled, and a form submitted all the same
  // sends nothing.
  const submit = within(confirmation()).getByRole("button", {
    name: "Record payment",
  }) as HTMLButtonElement;
  expect(submit.disabled).toBe(true);
  fireEvent.submit(confirmation().querySelector("form") as HTMLFormElement);
  await userEvent.type(
    within(confirmation()).getByLabelText("Check number"),
    "1001",
  );
  fireEvent.submit(confirmation().querySelector("form") as HTMLFormElement);
  expect(within(confirmation()).getByLabelText("Paid on")).toBeTruthy();
  // With a day and no check number, the field refuses.
  await userEvent.clear(within(confirmation()).getByLabelText("Check number"));
  setDate("Paid on", "2025-02-05");
  await balanceShown();
  expect(submit.disabled).toBe(false);
  await confirm("Record payment");
  await settled();

  await confirm("Cancel");
  expect(isOpen()).toBe(false);
  expect(screen.queryByLabelText("Paid on")).toBeNull();
  expect(buttonsIn(await rowOf(APPROVED))).toEqual(["Pay"]);
  const open = await rowOf(OPEN);
  await press(open, "Approve");
  await confirm("Cancel");
  expect(buttonsIn(await rowOf(OPEN))).toEqual(["Approve"]);
  // Nothing was sent: the list, the figures, and the balance of one day.
  expect(seen()).toEqual([WAITING, SUMMARY_ASKED, `${CASH}?on=2025-02-05`]);
});

// A retry of the same form values goes out under the same idempotency key;
// an edited form is another submission and gets a new one.
test("a retry sends the same key and an edited form a new one", async () => {
  const { calls } = stubFetch({
    ...reads(() => [APPROVED]),
    ...PLENTY,
    [PAY]: () => refusal(409, "insufficient_cash"),
  });
  renderPage();
  await fillCheck(await rowOf(APPROVED), "2025-02-05", "1001");

  await confirm("Record payment");
  await within(confirmation()).findByRole("alert");
  await confirm("Record payment");
  await vi.waitFor(async () =>
    expect(await sentTo(calls, PAY_PATH)).toHaveLength(2),
  );
  await within(confirmation()).findByRole("alert");
  // The date is edited: another payload.
  setDate("Paid on", "2025-02-06");
  await balanceShown();
  await confirm("Record payment");
  await vi.waitFor(async () =>
    expect(await sentTo(calls, PAY_PATH)).toHaveLength(3),
  );
  await within(confirmation()).findByRole("alert");
  // And edited back: the payload of the first two again, but the bill's
  // last submission was the other one, so this is a new submission too.
  setDate("Paid on", "2025-02-05");
  await balanceShown();
  await confirm("Record payment");
  await vi.waitFor(async () =>
    expect(await sentTo(calls, PAY_PATH)).toHaveLength(4),
  );

  const sent = await sentTo(calls, PAY_PATH);
  const keys = sent.map((body) => body.idempotency_key);
  expect(keys[0]).toMatch(/^[0-9a-f-]{36}$/);
  expect(keys[1]).toBe(keys[0]);
  expect(sent[1]?.payload).toEqual(sent[0]?.payload);
  expect(new Set(keys).size).toBe(3);
  expect(keys[2]).not.toBe(keys[0]);
  expect(keys[3]).not.toBe(keys[2]);
});

// A submission for another bill in between does not change the first
// bill's key, and two bills never share one.
test("a submission for another row leaves the first row's key alone", async () => {
  const other = bill(8, "approved");
  const { calls } = stubFetch({
    ...reads(() => [APPROVED, other]),
    ...PLENTY,
    [PAY]: () => refusal(409, "insufficient_cash"),
  });
  renderPage();

  for (const item of [APPROVED, other, APPROVED]) {
    const before = (await sentTo(calls, PAY_PATH)).length;
    await fillCheck(await rowOf(item), "2025-02-05", "1001");
    await confirm("Record payment");
    await vi.waitFor(async () =>
      expect(await sentTo(calls, PAY_PATH)).toHaveLength(before + 1),
    );
    await within(confirmation()).findByRole("alert");
    await confirm("Cancel");
  }

  const sent = await sentTo(calls, PAY_PATH);
  expect(sent.map((body) => body.payload.bill_id)).toEqual([
    APPROVED.id,
    other.id,
    APPROVED.id,
  ]);
  const keys = sent.map((body) => body.idempotency_key);
  expect(keys[2]).toBe(keys[0]);
  expect(keys[1]).not.toBe(keys[0]);
});

// Approving and paying one bill, and one action by two signed-in users,
// never share a key.
test("another command and another user get keys of their own", async () => {
  let bills = [OPEN];
  const { calls } = stubFetch({
    ...reads(() => bills),
    ...PLENTY,
    [APPROVE]: () => {
      bills = [bill(1, "approved")];
      return executed(APPROVED_RESULT);
    },
    [PAY]: () => refusal(409, "same_person"),
  });
  const accountant = staff("accountant");
  const view = renderPage(accountant);
  await press(await rowOf(OPEN), "Approve");
  await confirm("Record approval");
  await vi.waitFor(() => expect(isOpen()).toBe(false));
  // The list says the manager approved it, so the accountant is offered
  // Pay: the same bill, by another command.
  const row = await rowOf(OPEN);
  await vi.waitFor(() => expect(buttonsIn(row)).toEqual(["Pay"]));
  await fillCheck(row, "2025-02-05", "1001");
  await confirm("Record payment");
  await within(confirmation()).findByRole("alert");
  view.unmount();
  queryClient.clear();

  // Another accountant signs in and submits the very same payment.
  renderPage(staff("accountant", 7));
  await fillCheck(await rowOf(OPEN), "2025-02-05", "1001");
  await confirm("Record payment");
  await within(confirmation()).findByRole("alert");

  const approvals = await sentTo(calls, APPROVE_PATH);
  const payments = await sentTo(calls, PAY_PATH);
  expect(payments[1]?.payload).toEqual(payments[0]?.payload);
  const keys = [
    approvals[0]?.idempotency_key,
    payments[0]?.idempotency_key,
    payments[1]?.idempotency_key,
  ];
  expect(keys.every((key) => typeof key === "string")).toBe(true);
  expect(new Set(keys).size).toBe(3);
});

// The answer to a payment is lost and the payment had in fact been
// recorded: the page says the result is not known, the list is fetched
// again, the bill shows Paid, the confirmation is gone, and nothing is
// sent twice.
test("a lost answer to a payment that was recorded shows the bill paid", async () => {
  let bills = [APPROVED];
  const { calls, seen } = stubFetch({
    ...reads(() => bills),
    ...PLENTY,
    [PAY]: () => {
      // The server recorded it; the answer never arrives.
      bills = [bill(2, "paid")];
      return noAnswer();
    },
  });
  // Every bill is listed, so that the paid one stays in view.
  renderPage(ADMIN, `${PAGE}?status=all`);
  await fillCheck(await rowOf(APPROVED), "2025-02-05", "1001");

  await confirm("Record payment");

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(UNKNOWN);
  expect(isOpen()).toBe(false);
  const row = await rowOf(APPROVED);
  expect(statusOf(row)).toBe("Paid");
  expect(screen.queryByLabelText("Paid on")).toBeNull();
  expect(buttonsIn(row)).toEqual([]);
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(1);
  expect(seen().filter((request) => !request.startsWith(CASH))).toEqual([
    `${LIST}?limit=50&on=2026-12-15`,
    SUMMARY_ASKED,
    `POST ${PAY_PATH}`,
    `${LIST}?limit=50&on=2026-12-15`,
    SUMMARY_ASKED,
  ]);
});

// The answer is lost and the payment had not been recorded: the bill is
// still in the confirmation, and the same form values, submitted again, go
// out under the same key.
test("a lost answer to a payment that was not recorded can be sent again", async () => {
  let bills = [APPROVED];
  let attempts = 0;
  const { calls } = stubFetch({
    ...reads(() => bills),
    ...PLENTY,
    [PAY]: () => {
      attempts += 1;
      if (attempts === 1) {
        return noAnswer();
      }
      bills = [bill(2, "paid")];
      return executed(PAID_RESULT);
    },
  });
  renderPage(ADMIN, `${PAGE}?status=all`);
  await fillCheck(await rowOf(APPROVED), "2025-02-05", "1001");

  await confirm("Record payment");

  const alert = await within(confirmation()).findByRole("alert");
  expect(alert.textContent).toBe(UNKNOWN);
  // The confirmation is still there with the bill and what was entered.
  expect(confirmedRows()[0]?.[1]).toBe(APPROVED.invoice_number);
  expect(
    (within(confirmation()).getByLabelText("Paid on") as HTMLInputElement)
      .value,
  ).toBe("2025-02-05");
  expect(
    (within(confirmation()).getByLabelText("Check number") as HTMLInputElement)
      .value,
  ).toBe("1001");
  const submit = within(confirmation()).getByRole("button", {
    name: "Record payment",
  });
  await vi.waitFor(() =>
    expect((submit as HTMLButtonElement).disabled).toBe(false),
  );

  await userEvent.click(submit);

  await vi.waitFor(() => expect(isOpen()).toBe(false));
  expect(statusOf(await rowOf(APPROVED))).toBe("Paid");
  const sent = await sentTo(calls, PAY_PATH);
  expect(sent).toHaveLength(2);
  expect(sent[1]?.idempotency_key).toBe(sent[0]?.idempotency_key);
  expect(sent[1]?.payload).toEqual(sent[0]?.payload);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByRole("status").textContent).toBe("1 bill paid.");
});

// When the list cannot be fetched after a lost answer, nothing more is
// submitted until it has been.
test("after a lost answer the row waits for the list to be fetched again", async () => {
  let listRequestsMade = 0;
  const { calls } = stubFetch({
    [LIST]: () => {
      listRequestsMade += 1;
      return listRequestsMade === 2
        ? json(500, { detail: "Server error" })
        : json(200, page([APPROVED, OPEN]));
    },
    [SUMMARY]: () => json(200, summaryOf([APPROVED, OPEN])),
    ...PLENTY,
    [PAY]: () => noAnswer(),
  });
  renderPage();
  await fillCheck(await rowOf(APPROVED), "2025-02-05", "1001");

  await confirm("Record payment");

  const alert = await within(confirmation()).findByRole("alert");
  expect(alert.textContent).toContain(
    "The result is not known. The list could not be refreshed.",
  );
  const submit = within(confirmation()).getByRole("button", {
    name: "Record payment",
  }) as HTMLButtonElement;
  expect(submit.disabled).toBe(true);
  await userEvent.click(submit);
  // Nor does the form send anything if it is submitted some other way, and
  // neither Cancel nor Escape leads around the wait.
  fireEvent.submit(submit.closest("form") as HTMLFormElement);
  expect(
    (
      within(confirmation()).getByRole("button", {
        name: "Cancel",
      }) as HTMLButtonElement
    ).disabled,
  ).toBe(true);
  await pressEscape();
  await settled();
  expect(isOpen()).toBe(true);
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(1);
  expect(listRequestsMade).toBe(2);

  await confirm("Refresh the list");

  await vi.waitFor(() =>
    expect(within(confirmation()).getByRole("alert").textContent).toBe(UNKNOWN),
  );
  expect(listRequestsMade).toBe(3);
  await vi.waitFor(() => expect(submit.disabled).toBe(false));
  expect(
    within(confirmation()).queryByRole("button", { name: "Refresh the list" }),
  ).toBeNull();
  // The list is as it was, with the other bill in it.
  await confirm("Cancel");
  expect(buttonsIn(await rowOf(OPEN))).toEqual(["Approve"]);
});

// Each row of the associations page links to that association's bills, and
// the app routes the link to the page for a signed-in user, who is asked
// for once.
test("the associations page links to the bills page at its route", async () => {
  // A row's one link to a page is its name. Reached by the header's link
  // from the bills of an association, the name leads to the bills.
  const { seen } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, staff("manager")),
    "GET /api/work/associations": () =>
      json(200, {
        items: [
          {
            id: ASSOCIATION_ID,
            name: "Abbott Townhomes",
            kind: "townhome",
            state: "TX",
            unit_count: 84,
            waiting: 0,
            closed_through: null,
            open_from: null,
            operating_cash_cents: null,
            reserve_cash_cents: null,
          },
        ],
      }),
    ...reads(() => [OPEN, APPROVED]),
  });
  // Drawn alone the list has the manager the page below is drawn for.
  queryClient.setQueryData(SESSION_KEY, staff("manager"));
  const list = renderAt("/associations?tab=bills", <Associations />);
  const link = await screen.findByRole("link", { name: "Abbott Townhomes" });
  expect(link.getAttribute("href")).toBe(PAGE);
  // The name is the row's one link: no row links to the bills by name.
  expect(screen.queryByRole("link", { name: "Bills" })).toBeNull();
  list.unmount();
  queryClient.clear();

  renderAt(PAGE, <App />);

  expect(await screen.findByRole("heading", { name: "Bills" })).toBeTruthy();
  // The page reads the signed-in user from the session the app filled: a
  // manager is offered Approve and not Pay.
  expect(buttonsIn(await rowOf(OPEN))).toEqual(["Approve"]);
  expect(buttonsIn(await rowOf(APPROVED))).toEqual([]);
  expect(screen.getByText(staff("manager").email)).toBeTruthy();
  expect(seen().filter((request) => request === "GET /api/me")).toHaveLength(1);
  // The page asked for the bills that need a person and the four figures.
  expect(seen().slice(-2)).toEqual([WAITING, SUMMARY_ASKED]);
});

// --- U2-11: the four figures -------------------------------------------------------

/** The four figures at the top of the page: name, amount and note. */
function figures(): string[][] {
  const card = document.querySelector(".bill-figures");
  return Array.from(card?.querySelectorAll("dl > div") ?? [], (figure) =>
    Array.from(figure.children, (part) => part.textContent ?? ""),
  );
}

// protects=U2-11: the page opens on what waits for a person, and says at its top how many bills that is and what they come to, to approve and to pay;
// fails_when=a figure is missing, misnamed or out of order, shows another state's amount or count, writes one bill in the plural or a zero as an empty place, follows the filter, or the list is asked without status=waiting or the summary not at all;
// no_claim=answers are stubbed: the figures are the summary's, which the server's tests hold to the list.
test("the page opens on the bills that need a person, with four figures at its top", async () => {
  const summary: Summary = {
    open: { count: 1, amount_cents: 125000 },
    approved: { count: 24, amount_cents: 3786486 },
    waiting: { count: 25, amount_cents: 3911486 },
    overdue: { count: 9, amount_cents: 1137299 },
  };
  const { seen } = stubFetch({
    [LIST]: (request) =>
      // The list holds what is asked for, and the figures stay the same.
      new URL(request.url).searchParams.get("status") === "paid"
        ? json(200, page([PAID]))
        : json(200, page([OPEN, APPROVED])),
    [SUMMARY]: () => json(200, summary),
  });
  const view = renderPage();
  await rowOf(OPEN);

  expect(seen()).toEqual([WAITING, SUMMARY_ASKED]);
  expect(figures()).toEqual([
    ["Unpaid", "39,114.86", "25 bills"],
    ["To approve", "1,250.00", "1 bill"],
    ["To pay", "37,864.86", "24 bills"],
    ["Overdue", "11,372.99", "9 bills"],
  ]);
  // The card stands under the title and above the filter.
  const card = view.container.querySelector(".bill-figures");
  expect(card?.previousElementSibling?.tagName).toBe("H1");
  expect(card?.nextElementSibling?.className).toBe("filters");

  // The figures are of the whole association, whatever the filter.
  await userEvent.selectOptions(screen.getByLabelText("Status"), "Paid");
  await rowOf(PAID);
  expect(figures()[0]).toEqual(["Unpaid", "39,114.86", "25 bills"]);
  view.unmount();
  queryClient.clear();

  // Nothing waits: a zero is written out, and no bill is "0 bills".
  stubFetch(reads(() => [PAID]));
  renderPage();
  expect(await screen.findByText("No bills to show.")).toBeTruthy();
  expect(figures()).toEqual([
    ["Unpaid", "0.00", "0 bills"],
    ["To approve", "0.00", "0 bills"],
    ["To pay", "0.00", "0 bills"],
    ["Overdue", "0.00", "0 bills"],
  ]);
});

// --- U2-12: the table and the roles --------------------------------------------------

// protects=U2-12: a person who approves sees the account each bill is coded to and its day in words, and may choose several bills at once; a person who approved a bill is told why they are offered no button on it;
// fails_when=the admin's table has not its ten columns in order, a day is written as stored, the account is not its code and its name, the vendor is no link, a status is no pill of its colour, the approver is offered Pay or a tick box or is not told why, Choose all ticks a row that has no tick box or misses one that has, or the buttons beside the filter have a wrong count or stay when the ticks go;
// no_claim=answers are stubbed; an admin and five bills.
test("the table gives each bill its account, and ticks choose bills for one confirmation", async () => {
  const admin = staff("admin");
  const mine = bill(4, "approved", {
    approval: {
      approved_on: "2025-02-02",
      by: { type: "staff", id: admin.id, email: admin.email },
    },
  });
  const bills = [OPEN, bill(5, "open"), APPROVED, mine, PAID];
  stubFetch({
    [LIST]: () => json(200, page(bills)),
    [SUMMARY]: () => json(200, summaryOf(bills)),
  });
  renderPage(admin);
  await rowOf(OPEN);

  expect(
    screen.getAllByRole("columnheader").map((header) => header.textContent),
  ).toEqual([
    "",
    "Invoice date Due",
    "Vendor",
    "Invoice number",
    "Description",
    "Account",
    "Fund",
    "Amount",
    "Status",
    "Action",
  ]);
  const open = await rowOf(OPEN);
  expect(cellTexts(open)).toEqual([
    "",
    "Jan 20, 2025Feb 19, 2025Net 30, the defaultOverdue",
    "Evergreen Landscaping",
    "LS-2025-001",
    "January mowing",
    "6100 Landscaping",
    "Operating",
    "12,500.00",
    "To approve",
    "Approve",
  ]);
  // The vendor is still a link, and the status a pill of its colour: the
  // last pill of the row, since the first can be the mark of its due day.
  expect(
    within(open).getByRole("link", { name: "Evergreen Landscaping" }),
  ).toBeTruthy();
  expect(
    [OPEN, APPROVED, PAID].map(
      (item) =>
        Array.from(
          screen
            .getByText(item.invoice_number)
            .closest("tr")
            ?.querySelectorAll(".pill") ?? [],
        ).at(-1)?.className,
    ),
  ).toEqual(["pill amber", "pill amber", "pill green"]);

  // A bill this person approved: no tick box, no button, and the sentence,
  // which is no pill.
  const approvedByMe = await rowOf(mine);
  expect(within(approvedByMe).queryByRole("checkbox")).toBeNull();
  expect(buttonsIn(approvedByMe)).toEqual([]);
  const said = cellTexts(approvedByMe)[9];
  expect(said).toBe("You approved it, so another person pays.");
  expect(approvedByMe.lastElementChild?.querySelector(".pill")).toBeNull();
  // A bill another person approved is offered.
  expect(buttonsIn(await rowOf(APPROVED))).toEqual(["Pay"]);

  // The tick boxes are named, and none is ticked.
  const boxes = () => screen.getAllByRole("checkbox") as HTMLInputElement[];
  expect(boxes().map((box) => box.getAttribute("aria-label"))).toEqual([
    "Choose all",
    "Choose LS-2025-001",
    "Choose LS-2025-005",
    "Choose LS-2025-002",
  ]);
  expect(boxes().map((box) => box.checked)).toEqual([
    false,
    false,
    false,
    false,
  ]);
  const beside = () =>
    buttonsIn(
      screen.getByLabelText("Status").closest(".filters") as HTMLElement,
    );
  expect(beside()).toEqual([]);

  // One open bill ticked, then an approved one.
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Choose LS-2025-005" }),
  );
  expect(beside()).toEqual(["Approve 1 bill"]);
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Choose LS-2025-002" }),
  );
  expect(beside()).toEqual(["Approve 1 bill", "Pay 1 bill"]);
  expect(boxes()[0]?.checked).toBe(false);

  // Choose all ticks every row that has a tick box, and no other.
  await userEvent.click(screen.getByRole("checkbox", { name: "Choose all" }));
  expect(boxes().map((box) => box.checked)).toEqual([true, true, true, true]);
  expect(beside()).toEqual(["Approve 2 bills", "Pay 1 bill"]);
  // Unticking one unticks Choose all; unticking all takes the buttons away.
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Choose LS-2025-001" }),
  );
  expect(boxes().map((box) => box.checked)).toEqual([false, false, true, true]);
  expect(beside()).toEqual(["Approve 1 bill", "Pay 1 bill"]);
  await userEvent.click(screen.getByRole("checkbox", { name: "Choose all" }));
  await userEvent.click(screen.getByRole("checkbox", { name: "Choose all" }));
  expect(boxes().map((box) => box.checked)).toEqual([
    false,
    false,
    false,
    false,
  ]);
  expect(beside()).toEqual([]);

  // Changing the filter clears the ticks.
  await userEvent.click(screen.getByRole("checkbox", { name: "Choose all" }));
  expect(beside()).toEqual(["Approve 2 bills", "Pay 1 bill"]);
  await userEvent.selectOptions(screen.getByLabelText("Status"), "All");
  await vi.waitFor(() =>
    expect((screen.getByLabelText("Status") as HTMLSelectElement).value).toBe(
      "all",
    ),
  );
  await rowOf(OPEN);
  expect(boxes().map((box) => box.checked)).toEqual([
    false,
    false,
    false,
    false,
  ]);
  expect(beside()).toEqual([]);
});

// --- U2-13: the confirmation to approve ------------------------------------------------

// protects=U2-13: nothing is approved by one press: a row's button and the button for the ticked bills each put a confirmation in the place of the list, which says which bills and what they come to, and Cancel and Escape send nothing;
// fails_when=the list or the filter stays beside the confirmation, its heading, its rows or its total are wrong, an empty day is sent, Cancel or Escape sends a command, loses the ticks or leaves the keyboard elsewhere than on the button that opened it, or opening does not put the keyboard on the heading;
// no_claim=answers are stubbed; a manager and three open bills.
test("approving asks first, for one bill and for several, and Cancel and Escape send nothing", async () => {
  const cheap = bill(5, "open", {
    amount_cents: 4100,
    account: { code: "6200", name: "Plumbing" },
  });
  const reserve = bill(6, "open", {
    amount_cents: 90000000,
    account: { code: "7100", name: "Roofing" },
    fund: "reserve",
    invoice_date: "2025-02-10",
    due_date: "2025-03-12",
  });
  const bills = [reserve, OPEN, cheap];
  const { calls, seen } = stubFetch({
    ...reads(() => bills),
    [APPROVE]: () => executed(APPROVED_RESULT),
  });
  renderPage(staff("manager"));
  const row = await rowOf(OPEN);

  // A row's button: the confirmation, for that bill alone, in the place of
  // the filter and the list.
  const opener = within(row).getByRole("button", { name: "Approve" });
  await userEvent.click(opener);
  expect(isOpen()).toBe(true);
  expect(screen.queryByLabelText("Status")).toBeNull();
  expect(document.querySelector("table.bills")).toBeNull();
  const heading = within(confirmation()).getByRole("heading", { level: 2 });
  expect(heading.textContent).toBe("Approve 1 bill");
  // Opening puts the keyboard on the heading.
  expect(document.activeElement).toBe(heading);
  expect(
    within(confirmation())
      .getAllByRole("columnheader")
      .map((header) => header.textContent),
  ).toEqual(["Vendor", "Invoice number", "Account", "Fund", "Amount"]);
  expect(confirmedRows()).toEqual([
    [
      "Evergreen Landscaping",
      "LS-2025-001",
      "6100 Landscaping",
      "Operating",
      "12,500.00",
    ],
    ["Total", "", "", "", "12,500.00"],
  ]);
  expect(buttonsIn(confirmation())).toEqual(["Record approval", "Cancel"]);
  // The day's field refuses a day before the invoice's.
  expect(
    within(confirmation()).getByLabelText("Approved on").getAttribute("min"),
  ).toBe("2025-01-20");
  // The four figures and the role's line stay above it.
  expect(figures()).toHaveLength(4);
  expect(
    screen.getByText("Your role can approve bills and cannot pay them."),
  ).toBeTruthy();

  // Cancel sends nothing, brings the list back, and returns the keyboard
  // to the button that opened it.
  await confirm("Cancel");
  expect(isOpen()).toBe(false);
  expect(await sentTo(calls, APPROVE_PATH)).toEqual([]);
  await vi.waitFor(() =>
    expect(document.activeElement).toBe(
      within(
        screen.getByText(OPEN.invoice_number).closest("tr") as HTMLElement,
      ).getByRole("button", { name: "Approve" }),
    ),
  );

  // Two bills ticked: the button beside the filter opens it for both, in
  // the list's order.
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Choose LS-2025-005" }),
  );
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Choose LS-2025-006" }),
  );
  await userEvent.click(
    screen.getByRole("button", { name: "Approve 2 bills" }),
  );
  expect(
    within(confirmation()).getByRole("heading", { level: 2 }).textContent,
  ).toBe("Approve 2 bills");
  expect(document.activeElement).toBe(
    within(confirmation()).getByRole("heading", { level: 2 }),
  );
  expect(confirmedRows()).toEqual([
    [
      "Evergreen Landscaping",
      "LS-2025-006",
      "7100 Roofing",
      "Reserve",
      "900,000.00",
    ],
    [
      "Evergreen Landscaping",
      "LS-2025-005",
      "6200 Plumbing",
      "Operating",
      "41.00",
    ],
    ["Total", "", "", "", "900,041.00"],
  ]);
  expect(buttonsIn(confirmation())).toEqual(["Record 2 approvals", "Cancel"]);
  // The latest invoice date among the two.
  expect(
    within(confirmation()).getByLabelText("Approved on").getAttribute("min"),
  ).toBe("2025-02-10");

  // Escape does what Cancel does: nothing is sent, the list comes back
  // with its ticks, and the keyboard is on the button that opened it.
  await userEvent.keyboard("{Escape}");
  expect(isOpen()).toBe(false);
  expect(await sentTo(calls, APPROVE_PATH)).toEqual([]);
  expect(
    (screen.getAllByRole("checkbox") as HTMLInputElement[]).map(
      (box) => box.checked,
    ),
  ).toEqual([false, true, false, true]);
  await vi.waitFor(() =>
    expect(document.activeElement).toBe(
      screen.getByRole("button", { name: "Approve 2 bills" }),
    ),
  );
  expect(seen()).toEqual([WAITING, SUMMARY_ASKED]);

  // Opened again and confirmed with no day: each bill is its own command,
  // in the table's order, and neither holds a day.
  await userEvent.click(
    screen.getByRole("button", { name: "Approve 2 bills" }),
  );
  await confirm("Record 2 approvals");
  await vi.waitFor(async () =>
    expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(2),
  );
  const sent = await sentTo(calls, APPROVE_PATH);
  expect(sent.map((body) => body.payload)).toEqual([
    { bill_id: reserve.id },
    { bill_id: cheap.id },
  ]);
  expect(sent.some((body) => "approved_on" in body.payload)).toBe(false);
  expect(sent[0]?.idempotency_key).not.toBe(sent[1]?.idempotency_key);
  // Both were carried out: the confirmation closes, and the line says so
  // in the words for an approval.
  await vi.waitFor(() => expect(isOpen()).toBe(false));
  const line = await screen.findByText("2 bills approved.");
  expect(line.getAttribute("role")).toBe("status");
});

// --- U2-14: the confirmation to pay ----------------------------------------------------

/** The cards of the cash accounts: each card's heading, lines and warning. */
function cashCards(): string[][] {
  return Array.from(confirmation().querySelectorAll(".cash-card"), (card) =>
    Array.from(card.querySelectorAll("h3, p, dl > div"), (part) =>
      part.tagName === "DIV"
        ? Array.from(part.children, (child) => child.textContent ?? "").join(
            " | ",
          )
        : (part.textContent ?? ""),
    ),
  );
}

// protects=U2-14: before anything is paid a person is shown the bills, their total, and what the fund's cash account holds in the books on the day of payment and after the bills, and nothing is sent before they were shown it;
// fails_when=the parts stand in another order or the table outside the form, the cash is not asked with the day chosen, a card is headed otherwise than by its cash account with its bank account under it, a line shows a wrong figure or a zero as an empty place, "Available from that day on" shows when it is not less, the warning is missing when the sum is above what can be spared or disables the button, or the button is enabled before a day is chosen, while the balance is read or when it could not be read;
// no_claim=answers are stubbed; the figures are the cash endpoint's, which the server's tests hold to the ledger's rule.
test("paying asks first and shows what the cash account holds on the day", async () => {
  const roofing = bill(4, "approved", {
    amount_cents: 2000000,
    account: { code: "7100", name: "Roofing" },
    fund: "reserve",
  });
  const bills = [APPROVED, roofing];
  let cashRequests = 0;
  let answerCash: ((response: Response) => void) | undefined;
  const { calls, seen } = stubFetch({
    ...reads(() => bills),
    [CASH]: (request) => {
      cashRequests += 1;
      const on = new URL(request.url).searchParams.get("on");
      if (on === "2025-03-03") {
        // The first reading of this day waits; the others answer.
        return cashRequests === 1
          ? new Promise<Response>((resolve) => {
              answerCash = resolve;
            })
          : json(
              200,
              cashAnswer(
                request,
                { balance: 26403293, spare: 1000000 },
                { balance: 2000000, bank: null },
              ),
            );
      }
      return on === "2025-03-04"
        ? json(500, { detail: "figure too large" })
        : json(200, cashAnswer(request, { balance: 26403293 }));
    },
    [PAY]: () => refusal(409, "insufficient_cash"),
  });
  renderPage(staff("accountant"));
  await rowOf(APPROVED);
  await payAll(2);

  // The parts in order: the heading, and one form that holds the fields,
  // the table, the place of the balance and the two buttons.
  const section = confirmation();
  expect(Array.from(section.children, (child) => child.tagName)).toEqual([
    "H2",
    "FORM",
  ]);
  const form = section.querySelector("form") as HTMLFormElement;
  expect(Array.from(form.children, (child) => child.className)).toEqual([
    "confirmation-fields",
    "table-card",
    "cash-cards",
    "confirmation-buttons",
  ]);
  expect(form.querySelector("table.confirmation-bills")).not.toBeNull();
  expect(within(section).getByRole("heading", { level: 2 }).textContent).toBe(
    "Pay 2 bills",
  );
  // Before a day is chosen: the place says so, and the button is disabled.
  const submit = within(section).getByRole("button", {
    name: "Record 2 payments",
  }) as HTMLButtonElement;
  expect(form.querySelector(".cash-cards")?.textContent).toBe(
    "Choose the day of payment to see what the account holds.",
  );
  expect(submit.disabled).toBe(true);
  expect(seen().filter((request) => request.startsWith(CASH))).toEqual([]);
  // The day's field refuses a day before the latest approval.
  expect(within(section).getByLabelText("Paid on").getAttribute("min")).toBe(
    "2025-02-01",
  );

  // While the balance is read: it says so, and the button is disabled.
  setDate("Paid on", "2025-03-03");
  await userEvent.type(
    within(section).getByLabelText("First check number"),
    "2001",
  );
  await vi.waitFor(() => expect(answerCash).toBeDefined());
  expect(form.querySelector(".cash-cards")?.textContent).toBe(
    "Reading the balance…",
  );
  expect(submit.disabled).toBe(true);
  expect(seen().filter((request) => request.startsWith(CASH))).toEqual([
    `${CASH}?on=2025-03-03`,
  ]);
  fireEvent.submit(form);
  await settled();
  expect(await sentTo(calls, PAY_PATH)).toEqual([]);

  // The balance comes: a card for each fund among the bills, operating
  // first, each headed by its cash account with its bank account under it.
  answerCash?.(
    json(
      200,
      cashAnswer(
        new Request(`http://localhost${CASH_PATH}?on=2025-03-03`),
        { balance: 26403293, spare: 26403293 },
        { balance: 2000000, bank: null },
      ),
    ),
  );
  await balanceShown();
  expect(cashCards()).toEqual([
    [
      "Operating cash",
      "Operating account",
      "Balance in the books on Mar 3, 2025 | 264,032.93",
      "To pay, 1 bill | 12,500.00",
      "Balance after | 251,532.93",
    ],
    // No bank account is opened behind the reserve cash: the account's
    // name alone. The bill takes all it holds: a zero is written out.
    [
      "Reserve cash",
      "Balance in the books on Mar 3, 2025 | 20,000.00",
      "To pay, 1 bill | 20,000.00",
      "Balance after | 0.00",
    ],
  ]);
  expect(submit.disabled).toBe(false);
  expect(
    Array.from(form.children, (child) => child.className).indexOf("cash-cards"),
  ).toBe(2);

  // A day whose balance cannot be read: it says so, the button is
  // disabled, and Try again asks again.
  setDate("Paid on", "2025-03-04");
  const failed = await within(section).findByRole("alert");
  expect(failed.textContent).toBe("Could not read the balance. Try again");
  expect(submit.disabled).toBe(true);
  const before = cashRequests;
  await userEvent.click(
    within(failed).getByRole("button", { name: "Try again" }),
  );
  await vi.waitFor(() => expect(cashRequests).toBe(before + 1));
  expect(seen()[seen().length - 1]).toBe(`${CASH}?on=2025-03-04`);
  expect(submit.disabled).toBe(true);

  // The first day again, read anew: less can be spared than the account
  // holds, and less than the bill.
  setDate("Paid on", "2025-03-03");
  await balanceShown();
  expect(cashCards()[0]).toEqual([
    "Operating cash",
    "Operating account",
    "Balance in the books on Mar 3, 2025 | 264,032.93",
    "Available from that day on | 10,000.00",
    "To pay, 1 bill | 12,500.00",
    "Balance after | 251,532.93",
    "This account cannot cover 12,500.00 from Mar 3, 2025 on. The ledger refuses a payment it cannot cover.",
  ]);
  // The reserve account can spare exactly its bill: no warning there.
  expect(cashCards()[1]).toHaveLength(4);
  // The page informs and does not refuse: the button is enabled, and the
  // command decides.
  expect(submit.disabled).toBe(false);
  await userEvent.click(submit);
  const alert = await within(section).findByRole("alert");
  expect(alert.textContent).toBe(
    `0 of 2 bills were paid. LS-2025-002: ${NO_CASH} 1 bill was not sent.`,
  );
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(1);
  // The message stands between the balance and the two buttons.
  expect(Array.from(form.children, (child) => child.className)).toEqual([
    "confirmation-fields",
    "table-card",
    "cash-cards",
    "error confirmation-message",
    "confirmation-buttons",
  ]);
});

// protects=U2-14: one bill is paid with the payload it had, and several bills each get a check number or a reference of their own, so that no bill is paid with another's;
// fails_when=three bills by check do not get the first number and the two after it in the table's order, the first number may be so large that a later one is no check number, a bill by bank transfer is sent with another bill's reference or with none, Enter in a reference does not press the form's button, or a day before the latest approval is sent;
// no_claim=answers are stubbed; jsdom checks the fields as a browser does, by their own attributes.
test("several bills are paid each with its own check number or its own reference", async () => {
  const second = bill(4, "approved", { amount_cents: 4100 });
  const third = bill(5, "approved", {
    amount_cents: 700,
    approval: {
      approved_on: "2025-02-20",
      by: { ...BY_MANAGER, email: "manager2@alder.example.com" },
    },
  });
  const bills = [APPROVED, second, third];
  const { calls } = stubFetch({
    ...reads(() => bills),
    ...PLENTY,
    [PAY]: () => refusal(409, "duplicate"),
  });
  renderPage(staff("accountant"));
  await rowOf(APPROVED);
  await payAll(3);
  const section = confirmation();

  // By check: one field for the first number, and a column that shows
  // each bill's own.
  const first = within(section).getByLabelText(
    "First check number",
  ) as HTMLInputElement;
  expect(within(section).queryByLabelText("Check number")).toBeNull();
  expect([
    first.type,
    first.required,
    first.min,
    first.max,
    first.step,
  ]).toEqual(["number", true, "1", "999999997", "1"]);
  expect(
    within(section)
      .getAllByRole("columnheader")
      .map((header) => header.textContent),
  ).toEqual([
    "Vendor",
    "Invoice number",
    "Due",
    "Account",
    "Fund",
    "Amount",
    "Check number",
  ]);
  expect(confirmedRows().map((row) => row[6])).toEqual(["", "", "", ""]);
  await userEvent.type(first, "2001");
  expect(confirmedRows().map((row) => [row[1], row[6]])).toEqual([
    ["LS-2025-002", "2001"],
    ["LS-2025-004", "2002"],
    ["LS-2025-005", "2003"],
    ["", ""],
  ]);
  expect(confirmedRows()[3]?.[5]).toBe("12,548.00");

  // A day before the latest approval among the three is refused by the
  // field: nothing is sent.
  expect(within(section).getByLabelText("Paid on").getAttribute("min")).toBe(
    "2025-02-20",
  );
  setDate("Paid on", "2025-02-19");
  await balanceShown();
  await confirm("Record 3 payments");
  await settled();
  expect(await sentTo(calls, PAY_PATH)).toEqual([]);
  expect(
    (within(section).getByLabelText("Paid on") as HTMLInputElement).validity
      .rangeUnderflow,
  ).toBe(true);

  // On that day it goes: the first bill with the first number. It is
  // refused, so the run stops there.
  setDate("Paid on", "2025-02-20");
  await balanceShown();
  await confirm("Record 3 payments");
  await within(section).findByRole("alert");
  expect((await sentTo(calls, PAY_PATH)).map((body) => body.payload)).toEqual([
    {
      bill_id: APPROVED.id,
      paid_date: "2025-02-20",
      amount_cents: 1250000,
      method: "check",
      check_number: 2001,
    },
  ]);

  // By bank transfer: a field for each bill, named for assistive
  // technology by its invoice number, required, of at most 100 characters.
  await userEvent.selectOptions(
    within(section).getByLabelText("Method"),
    "Bank transfer",
  );
  expect(within(section).queryByLabelText("First check number")).toBeNull();
  expect(within(section).queryByLabelText("Reference")).toBeNull();
  expect(
    within(section)
      .getAllByRole("columnheader")
      .map((header) => header.textContent)[6],
  ).toBe("Reference");
  const references = ["LS-2025-002", "LS-2025-004", "LS-2025-005"].map(
    (number) =>
      within(section).getByRole("textbox", {
        name: `Reference for ${number}`,
      }) as HTMLInputElement,
  );
  expect(references.map((field) => [field.required, field.maxLength])).toEqual([
    [true, 100],
    [true, 100],
    [true, 100],
  ]);
  // The fields are inside the form, in the bills' own rows.
  expect(
    references.every((field) => field.form === section.querySelector("form")),
  ).toBe(true);
  // One reference left empty is refused by its field: nothing is sent.
  await userEvent.type(references[0] as HTMLInputElement, "ACH-1");
  await userEvent.type(references[2] as HTMLInputElement, "ACH-3");
  await confirm("Record 3 payments");
  await settled();
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(1);
  // Enter in a reference presses the form's own button.
  await userEvent.type(references[1] as HTMLInputElement, " ACH-2 {Enter}");
  await vi.waitFor(async () =>
    expect(await sentTo(calls, PAY_PATH)).toHaveLength(2),
  );
  expect((await sentTo(calls, PAY_PATH))[1]?.payload).toEqual({
    bill_id: APPROVED.id,
    paid_date: "2025-02-20",
    amount_cents: 1250000,
    method: "ach",
    reference: "ACH-1",
  });
});

// protects=U2-14 and the rule that a bill is never paid with another bill's reference: several bills by bank transfer each go out with the reference typed in their own row, its ends trimmed, and with no check number;
// fails_when=a bill is sent with the reference of another row, with the first row's for all, with its ends untrimmed, or with a check number beside it;
// no_claim=answers are stubbed; three bills, all carried out.
test("by bank transfer each bill is sent with the reference of its own row", async () => {
  const { calls, first } = scripted({}, 3);
  renderPage(staff("accountant"));
  await rowOf(first);
  await payAll(3);
  setDate("Paid on", "2025-02-05");
  await userEvent.selectOptions(
    within(confirmation()).getByLabelText("Method"),
    "Bank transfer",
  );
  // Typed out of order, so that the order of typing is not the order of
  // the rows.
  for (const [number, reference] of [
    ["LS-2025-005", " WIRE-5 "],
    ["LS-2025-002", "WIRE-2"],
    ["LS-2025-004", "WIRE-4"],
  ] as const) {
    await userEvent.type(
      within(confirmation()).getByRole("textbox", {
        name: `Reference for ${number}`,
      }),
      reference,
    );
  }
  expect(confirmedRows().map((row) => [row[1], row[6]])).toEqual([
    ["LS-2025-002", "[WIRE-2]"],
    ["LS-2025-004", "[WIRE-4]"],
    ["LS-2025-005", "[ WIRE-5 ]"],
    ["", ""],
  ]);
  await balanceShown();

  await confirm("Record 3 payments");

  expect(await screen.findByText("3 bills paid.")).toBeTruthy();
  expect((await sentTo(calls, PAY_PATH)).map((body) => body.payload)).toEqual([
    {
      bill_id: bill(2, "approved").id,
      paid_date: "2025-02-05",
      amount_cents: 1250000,
      method: "ach",
      reference: "WIRE-2",
    },
    {
      bill_id: bill(4, "approved").id,
      paid_date: "2025-02-05",
      amount_cents: 1250000,
      method: "ach",
      reference: "WIRE-4",
    },
    {
      bill_id: bill(5, "approved").id,
      paid_date: "2025-02-05",
      amount_cents: 1250000,
      method: "ach",
      reference: "WIRE-5",
    },
  ]);
});

// --- U2-15: several are sent one at a time ---------------------------------------------

/** Three approved bills, and a stub that answers each payment when told. */
function threeToPay() {
  const bills = [bill(2, "approved"), bill(4, "approved"), bill(5, "approved")];
  const waiting: ((response: Response) => void)[] = [];
  const state = { bills };
  const stub = stubFetch({
    ...reads(() => state.bills),
    ...PLENTY,
    [PAY]: () =>
      new Promise<Response>((resolve) => {
        waiting.push(resolve);
      }),
  });
  /** Answer the payment in flight as carried out, and mark its bill paid. */
  async function carryOut() {
    const number = waiting.length;
    const sent = await sentTo(stub.calls, PAY_PATH);
    const paidId = String(sent[number - 1]?.payload.bill_id);
    state.bills = state.bills.map((item) =>
      item.id === paidId ? { ...item, status: "paid" as const } : item,
    );
    waiting[number - 1]?.(executed(PAID_RESULT));
  }
  return { ...stub, bills, waiting, carryOut };
}

// protects=U2-15 and the rule that each bill is its own command: several bills are paid one after the other, never side by side, each under a key of its own, and a person cannot send them twice or stop them half seen;
// fails_when=the second command is sent before the first is answered, the commands go in another order than the table's, two share a key, a second submit sends more, Escape closes the confirmation while the page sends, the list or the summary is not asked again exactly once at the end, the line does not say how many were paid, or the keyboard is not put on it;
// no_claim=answers are stubbed, each held until the test gives it.
test("several bills are sent one at a time, in the table's order", async () => {
  const { calls, seen, bills, waiting, carryOut } = threeToPay();
  renderPage(staff("accountant"));
  await rowOf(bills[0] as Bill);
  await payAll(3);
  setDate("Paid on", "2025-02-05");
  await userEvent.type(
    within(confirmation()).getByLabelText("First check number"),
    "2001",
  );
  await balanceShown();
  const form = confirmation().querySelector("form") as HTMLFormElement;
  const before = seen().length;

  await confirm("Record 3 payments");
  await vi.waitFor(() => expect(waiting).toHaveLength(1));
  // The first is on its way and not yet answered: no second is sent, a
  // second submit sends nothing, and Escape leaves the confirmation open.
  expect(within(confirmation()).getByText("Sending 1 of 3…")).toBeTruthy();
  fireEvent.submit(form);
  await pressEscape();
  await settled();
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(1);
  expect(isOpen()).toBe(true);
  const controls = Array.from(
    form.querySelectorAll<HTMLInputElement>("input, select, button"),
  );
  expect(controls.length).toBeGreaterThanOrEqual(5);
  expect(controls.every((control) => control.disabled)).toBe(true);
  // The table holds all three while they are sent.
  expect(confirmedRows()).toHaveLength(4);

  await carryOut();
  await vi.waitFor(() => expect(waiting).toHaveLength(2));
  expect(within(confirmation()).getByText("Sending 2 of 3…")).toBeTruthy();
  await settled();
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(2);
  // Nothing is asked again between two commands.
  expect(seen().slice(before)).toEqual([
    `POST ${PAY_PATH}`,
    `POST ${PAY_PATH}`,
  ]);

  await carryOut();
  await vi.waitFor(() => expect(waiting).toHaveLength(3));
  expect(within(confirmation()).getByText("Sending 3 of 3…")).toBeTruthy();
  await carryOut();

  // All three were carried out: the confirmation closes, the list and the
  // summary are each asked once more, and the line says what was done and
  // holds the keyboard's place.
  await vi.waitFor(() => expect(isOpen()).toBe(false));
  const line = await screen.findByText("3 bills paid.");
  expect(line.getAttribute("role")).toBe("status");
  await vi.waitFor(() => expect(document.activeElement).toBe(line));
  expect(seen().slice(before)).toEqual([
    `POST ${PAY_PATH}`,
    `POST ${PAY_PATH}`,
    `POST ${PAY_PATH}`,
    WAITING,
    SUMMARY_ASKED,
  ]);
  expect(await screen.findByText("No bills to show.")).toBeTruthy();
  expect(figures()[0]).toEqual(["Unpaid", "0.00", "0 bills"]);

  // In the table's order, each with its own number and its own key.
  const sent = await sentTo(calls, PAY_PATH);
  expect(
    sent.map((body) => [body.payload.bill_id, body.payload.check_number]),
  ).toEqual([
    [bills[0]?.id, 2001],
    [bills[1]?.id, 2002],
    [bills[2]?.id, 2003],
  ]);
  expect(new Set(sent.map((body) => body.idempotency_key)).size).toBe(3);
});

// protects=U2-15: a person who leaves the page while it sends stops the run: nothing is sent after the command in flight;
// fails_when=a second command is sent after the page was left, when the answer to the first comes;
// no_claim=answers are stubbed; the command in flight may still be carried out, which the spec accepts.
test("when the page is left while it sends, nothing is sent after the command in flight", async () => {
  const { calls, bills, waiting, carryOut } = threeToPay();
  const view = renderPage(staff("accountant"));
  await rowOf(bills[0] as Bill);
  await payAll(3);
  setDate("Paid on", "2025-02-05");
  await userEvent.type(
    within(confirmation()).getByLabelText("First check number"),
    "2001",
  );
  await balanceShown();
  await confirm("Record 3 payments");
  await vi.waitFor(() => expect(waiting).toHaveLength(1));

  // The page is left; then the answer comes.
  view.unmount();
  await carryOut();
  await settled();
  await settled();
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(1);
  expect(waiting).toHaveLength(1);
});

// --- U2-16: a stop part of the way -----------------------------------------------------

type Outcome = "executed" | "already_paid" | "insufficient_cash" | "lost";

/**
 * Approved bills 2, 4, 5 and 6, and a stub of the payment command that
 * answers each call by `script`, a call number to an outcome; a call the
 * script does not name is carried out. A bill that is carried out, or that
 * the script says was already paid, is paid in what the list then gives.
 */
function scripted(script: Record<number, Outcome>, count = 4) {
  const numbers = [2, 4, 5, 6].slice(0, count);
  const state = { bills: numbers.map((number) => bill(number, "approved")) };
  let made = 0;
  const markPaid = (id: string) => {
    state.bills = state.bills.map((item) =>
      item.id === id ? { ...item, status: "paid" as const } : item,
    );
  };
  const stub = stubFetch({
    ...reads(() => state.bills),
    ...PLENTY,
    [PAY]: async (request) => {
      made += 1;
      const outcome = script[made] ?? "executed";
      const id = await billOf(request);
      if (outcome === "executed") {
        markPaid(id);
        return executed(PAID_RESULT);
      }
      if (outcome === "already_paid") {
        markPaid(id);
        return refusal(409, "already_paid");
      }
      if (outcome === "lost") {
        return noAnswer();
      }
      return refusal(409, outcome);
    },
  });
  return { ...stub, state, markPaid, first: state.bills[0] as Bill };
}

/** Open the confirmation for every approved bill, by check from 2001. */
async function payAllByCheck(
  count: number,
  first: Bill,
  user = staff("accountant"),
) {
  const view = renderPage(user);
  await rowOf(first);
  await payAll(count);
  setDate("Paid on", "2025-02-05");
  await userEvent.type(
    within(confirmation()).getByLabelText("First check number"),
    "2001",
  );
  await balanceShown();
  return view;
}

/** Each bill of the confirmation with its check number, and the field. */
function numbering(): { rows: string[][]; field: string } {
  return {
    rows: confirmedRows()
      .slice(0, -1)
      .map((row) => [row[1] ?? "", row[6] ?? ""]),
    field: (
      within(confirmation()).getByLabelText(
        "First check number",
      ) as HTMLInputElement
    ).value,
  };
}

// protects=U2-16 and the rule that nothing is paid twice or with another bill's check number: a run stops at the first bill that is not carried out, says what was done and what was not, and each bill left keeps the number it was shown with;
// fails_when=a third command is sent after the second was refused, the message miscounts or names another bill, a bill that was paid stays in the confirmation, a bill left changes its check number, the field does not show the first bill left's number, the second press sends for a bill that was paid or under a new key for an unchanged payload, or the line at the end miscounts;
// no_claim=answers are stubbed; four bills by check from 2001.
test("a run that stops part of the way keeps what is left, each with its number", async () => {
  const { calls, seen, first } = scripted({ 2: "insufficient_cash" });
  await payAllByCheck(4, first);
  expect(numbering()).toEqual({
    rows: [
      ["LS-2025-002", "2001"],
      ["LS-2025-004", "2002"],
      ["LS-2025-005", "2003"],
      ["LS-2025-006", "2004"],
    ],
    field: "2001",
  });
  const before = seen().length;

  await confirm("Record 4 payments");

  // Two commands were sent and no third.
  const alert = await within(confirmation()).findByRole("alert");
  expect(alert.textContent).toBe(
    `1 of 4 bills was paid. LS-2025-004: ${NO_CASH} 2 bills were not sent.`,
  );
  await settled();
  expect(
    (await sentTo(calls, PAY_PATH)).map((body) => body.payload.check_number),
  ).toEqual([2001, 2002]);
  // A bill of the run was carried out: the list, the figures and the
  // balance are asked again.
  expect(seen().slice(before)).toEqual([
    `POST ${PAY_PATH}`,
    `POST ${PAY_PATH}`,
    WAITING,
    SUMMARY_ASKED,
    `${CASH}?on=2025-02-05`,
  ]);
  // The confirmation holds the second, third and fourth, each with the
  // number it was shown with, and the field shows the first number plus one.
  expect(numbering()).toEqual({
    rows: [
      ["LS-2025-004", "2002"],
      ["LS-2025-005", "2003"],
      ["LS-2025-006", "2004"],
    ],
    field: "2002",
  });
  expect(
    within(confirmation()).getByRole("heading", { level: 2 }).textContent,
  ).toBe("Pay 3 bills");
  expect(buttonsIn(confirmation())).toEqual(["Record 3 payments", "Cancel"]);
  expect(figures()[2]).toEqual(["To pay", "37,500.00", "3 bills"]);

  // A second press sends the second bill under the key it had, then the
  // third and the fourth.
  await balanceShown();
  await confirm("Record 3 payments");
  expect(await screen.findByText("4 bills paid.")).toBeTruthy();
  expect(isOpen()).toBe(false);
  const sent = await sentTo(calls, PAY_PATH);
  expect(sent.map((body) => body.payload.check_number)).toEqual([
    2001, 2002, 2002, 2003, 2004,
  ]);
  expect(sent[2]?.payload).toEqual(sent[1]?.payload);
  expect(sent[2]?.idempotency_key).toBe(sent[1]?.idempotency_key);
  expect(new Set(sent.map((body) => body.idempotency_key)).size).toBe(4);
});

// protects=U2-16 for approvals: a run of approvals stops at the first bill that is not carried out, says what was done and what was not in the words for an approval, and a second press sends the bill that stopped it under the key it had;
// fails_when=a third approval is sent after the second was refused, the sentences are a payment's or miscount, a bill that was approved is sent again, an unchanged bill goes out under a new key, the balance of a cash account is asked for, or the line at the end miscounts;
// no_claim=answers are stubbed; three open bills and a manager.
test("a run of approvals that stops part of the way says so and is taken up again", async () => {
  const state = { bills: [OPEN, bill(5, "open"), bill(6, "open")] };
  let made = 0;
  const { calls, seen } = stubFetch({
    ...reads(() => state.bills),
    [APPROVE]: async (request) => {
      made += 1;
      if (made === 2) {
        return refusal(409, "approved_before_invoice");
      }
      const id = await billOf(request);
      state.bills = state.bills.map((item) =>
        item.id === id
          ? {
              ...item,
              status: "approved" as const,
              approval: {
                approved_on: "2025-02-01",
                by: { ...BY_MANAGER, email: "manager2@alder.example.com" },
              },
            }
          : item,
      );
      return executed(APPROVED_RESULT);
    },
  });
  renderPage(staff("manager"));
  await rowOf(OPEN);
  await userEvent.click(screen.getByRole("checkbox", { name: "Choose all" }));
  await userEvent.click(
    screen.getByRole("button", { name: "Approve 3 bills" }),
  );
  const before = seen().length;

  await confirm("Record 3 approvals");

  // Two commands were sent and no third.
  const alert = await within(confirmation()).findByRole("alert");
  expect(alert.textContent).toBe(
    "1 of 3 bills was approved. LS-2025-005: A bill cannot be approved before its invoice date. 1 bill was not sent.",
  );
  await settled();
  // A bill of the run was carried out: the list and the figures are asked
  // again, and no balance, which an approval does not need.
  expect(seen().slice(before)).toEqual([
    `POST ${APPROVE_PATH}`,
    `POST ${APPROVE_PATH}`,
    WAITING,
    SUMMARY_ASKED,
  ]);
  // The confirmation holds the two that are still open.
  expect(confirmedRows().map((row) => row[1])).toEqual([
    "LS-2025-005",
    "LS-2025-006",
    "",
  ]);
  expect(
    within(confirmation()).getByRole("heading", { level: 2 }).textContent,
  ).toBe("Approve 2 bills");
  expect(buttonsIn(confirmation())).toEqual(["Record 2 approvals", "Cancel"]);

  // A second press sends the second bill under the key it had, and then
  // the third.
  await confirm("Record 2 approvals");
  expect(await screen.findByText("3 bills approved.")).toBeTruthy();
  expect(isOpen()).toBe(false);
  const sent = await sentTo(calls, APPROVE_PATH);
  expect(sent.map((body) => body.payload)).toEqual([
    { bill_id: OPEN.id },
    { bill_id: bill(5, "open").id },
    { bill_id: bill(5, "open").id },
    { bill_id: bill(6, "open").id },
  ]);
  expect(sent[2]?.idempotency_key).toBe(sent[1]?.idempotency_key);
  expect(new Set(sent.map((body) => body.idempotency_key)).size).toBe(3);
});

// protects=U2-16: a bill that stopped a run and is sent again with another day is another submission, with a key of its own; and when the person changes the first check number, the bills left are numbered from it by their place;
// fails_when=the second bill goes out under the key it had though its day changed, or a changed first number leaves a bill its old number or numbers a bill that has left;
// no_claim=answers are stubbed; four bills by check from 2001.
test("after a stop, a changed day is a new key and a changed first number numbers the bills left", async () => {
  const { calls, first } = scripted({
    2: "insufficient_cash",
    3: "insufficient_cash",
  });
  await payAllByCheck(4, first);
  await confirm("Record 4 payments");
  await within(confirmation()).findByRole("alert");

  // The day is changed first: the second bill has a new key.
  setDate("Paid on", "2025-02-06");
  await balanceShown();
  await confirm("Record 3 payments");
  await vi.waitFor(async () =>
    expect(await sentTo(calls, PAY_PATH)).toHaveLength(3),
  );
  await within(confirmation()).findByRole("alert");
  const sent = await sentTo(calls, PAY_PATH);
  expect(sent[2]?.payload.bill_id).toBe(sent[1]?.payload.bill_id);
  expect(sent[2]?.payload.check_number).toBe(2002);
  expect(sent[2]?.payload.paid_date).toBe("2025-02-06");
  expect(sent[2]?.idempotency_key).not.toBe(sent[1]?.idempotency_key);
  // Nothing more was carried out: one of four, across both presses.
  expect(within(confirmation()).getByRole("alert").textContent).toBe(
    `1 of 4 bills was paid. LS-2025-004: ${NO_CASH} 2 bills were not sent.`,
  );

  // The person changes the field: the three left are numbered from the
  // new number, by their place.
  const field = within(confirmation()).getByLabelText("First check number");
  await userEvent.clear(field);
  await userEvent.type(field, "500");
  expect(numbering()).toEqual({
    rows: [
      ["LS-2025-004", "500"],
      ["LS-2025-005", "501"],
      ["LS-2025-006", "502"],
    ],
    field: "500",
  });
  expect((field as HTMLInputElement).max).toBe("999999997");
  await confirm("Record 3 payments");
  expect(await screen.findByText("4 bills paid.")).toBeTruthy();
  expect(
    (await sentTo(calls, PAY_PATH))
      .slice(3)
      .map((body) => body.payload.check_number),
  ).toEqual([500, 501, 502]);
});

// protects=U2-16: a bill the ledger says has changed leaves the confirmation, and the bills after it keep their own numbers, so that no check number moves to another bill;
// fails_when=the list is not asked again after already_paid, the bill stays in the confirmation, the field shows another number than the first plus two, the third or the fourth goes out with another number, a command is sent for the bill that left, or the line counts it as paid by this confirmation;
// no_claim=answers are stubbed; four bills by check from 2001.
test("a bill that has changed leaves the confirmation, and the others keep their numbers", async () => {
  const { calls, seen, first } = scripted({ 2: "already_paid" });
  await payAllByCheck(4, first);
  const before = seen().length;

  await confirm("Record 4 payments");

  const alert = await within(confirmation()).findByRole("alert");
  expect(alert.textContent).toBe(
    `1 of 4 bills was paid. LS-2025-004: ${CHANGED} 2 bills were not sent.`,
  );
  expect(listRequests(seen().slice(before))).toEqual([WAITING]);
  // The second bill has left; the field shows the first number plus two.
  expect(numbering()).toEqual({
    rows: [
      ["LS-2025-005", "2003"],
      ["LS-2025-006", "2004"],
    ],
    field: "2003",
  });
  expect(
    (
      within(confirmation()).getByLabelText(
        "First check number",
      ) as HTMLInputElement
    ).max,
  ).toBe("999999998");
  expect(buttonsIn(confirmation())).toEqual(["Record 2 payments", "Cancel"]);

  // A second press sends the third with the first number plus two and the
  // fourth with the first number plus three, and no other command.
  await balanceShown();
  await confirm("Record 2 payments");
  expect(await screen.findByText("3 bills paid.")).toBeTruthy();
  const sent = await sentTo(calls, PAY_PATH);
  expect(
    sent.map((body) => [body.payload.bill_id, body.payload.check_number]),
  ).toEqual([
    [bill(2, "approved").id, 2001],
    [bill(4, "approved").id, 2002],
    [bill(5, "approved").id, 2003],
    [bill(6, "approved").id, 2004],
  ]);
});

// protects=U2-16: a confirmation that was opened for several bills keeps the fields for several down to one row, so that the last bill keeps the number it was shown with;
// fails_when=with one bill left the field is Check number and not First check number, the column of check numbers is gone, or the heading and the button do not count the one bill left;
// no_claim=answers are stubbed; three bills by check, the third refused.
test("a confirmation opened for three and left with one keeps the fields for several", async () => {
  const { calls, first } = scripted({ 3: "insufficient_cash" }, 3);
  await payAllByCheck(3, first);

  await confirm("Record 3 payments");

  const alert = await within(confirmation()).findByRole("alert");
  expect(alert.textContent).toBe(
    `2 of 3 bills were paid. LS-2025-005: ${NO_CASH}`,
  );
  expect(
    within(confirmation()).getByRole("heading", { level: 2 }).textContent,
  ).toBe("Pay 1 bill");
  expect(buttonsIn(confirmation())).toEqual(["Record payment", "Cancel"]);
  expect(within(confirmation()).queryByLabelText("Check number")).toBeNull();
  expect(numbering()).toEqual({
    rows: [["LS-2025-005", "2003"]],
    field: "2003",
  });
  expect(
    within(confirmation())
      .getAllByRole("columnheader")
      .map((header) => header.textContent)[6],
  ).toBe("Check number");
  expect(cashCards()[0]?.[3]).toBe("To pay, 1 bill | 12,500.00");

  await balanceShown();
  await confirm("Record payment");
  expect(await screen.findByText("3 bills paid.")).toBeTruthy();
  expect(
    (await sentTo(calls, PAY_PATH)).map((body) => body.payload.check_number),
  ).toEqual([2001, 2002, 2003, 2003]);
});

// --- U2-17: no answer ------------------------------------------------------------------

// protects=U2-17: when a command of a run has no answer the run stops, the list is asked again, and a bill the list then shows paid is not sent again;
// fails_when=a third command is sent after the second had no answer, the list is not asked again, the bill the list shows paid stays in the confirmation or is sent again, or the third goes out with another number than the first plus two;
// no_claim=answers are stubbed; three bills by check; the second was in fact recorded.
test("after no answer, a bill the list shows paid has left and is not sent again", async () => {
  const { calls, seen, first, markPaid } = scripted({ 2: "lost" }, 3);
  await payAllByCheck(3, first);
  // The server will have recorded the second payment, though its answer
  // never arrives: what the list gives from now on shows that bill paid.
  // The page, which has the list it loaded, still shows it approved.
  markPaid(bill(4, "approved").id);
  const before = seen().length;

  await confirm("Record 3 payments");

  const alert = await within(confirmation()).findByRole("alert");
  expect(alert.textContent).toBe(
    `1 of 3 bills was paid. LS-2025-004: ${UNKNOWN} 1 bill was not sent.`,
  );
  await settled();
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(2);
  expect(listRequests(seen().slice(before))).toEqual([WAITING]);
  expect(numbering()).toEqual({
    rows: [["LS-2025-005", "2003"]],
    field: "2003",
  });

  await balanceShown();
  await confirm("Record payment");
  // The second bill is not in K: it left because the list shows it paid.
  expect(await screen.findByText("2 bills paid.")).toBeTruthy();
  const sent = await sentTo(calls, PAY_PATH);
  expect(
    sent.map((body) => [body.payload.bill_id, body.payload.check_number]),
  ).toEqual([
    [bill(2, "approved").id, 2001],
    [bill(4, "approved").id, 2002],
    [bill(5, "approved").id, 2003],
  ]);
});

// protects=U2-17: a bill whose command had no answer and that the list still shows approved stays, and is sent again with the same values under the same key, so that an attempt the server did carry out is answered from the stored result;
// fails_when=the bill leaves the confirmation or changes its number, or the second press sends it with other values or under a new key;
// no_claim=answers are stubbed; three bills by check; the second was not recorded.
test("after no answer, a bill the list still shows approved is sent again under the same key", async () => {
  const { calls, first } = scripted({ 2: "lost" }, 3);
  await payAllByCheck(3, first);

  await confirm("Record 3 payments");

  const alert = await within(confirmation()).findByRole("alert");
  expect(alert.textContent).toBe(
    `1 of 3 bills was paid. LS-2025-004: ${UNKNOWN} 1 bill was not sent.`,
  );
  expect(numbering()).toEqual({
    rows: [
      ["LS-2025-004", "2002"],
      ["LS-2025-005", "2003"],
    ],
    field: "2002",
  });

  await balanceShown();
  await confirm("Record 2 payments");
  expect(await screen.findByText("3 bills paid.")).toBeTruthy();
  const sent = await sentTo(calls, PAY_PATH);
  expect(sent.map((body) => body.payload.check_number)).toEqual([
    2001, 2002, 2002, 2003,
  ]);
  expect(sent[2]?.payload).toEqual(sent[1]?.payload);
  expect(sent[2]?.idempotency_key).toBe(sent[1]?.idempotency_key);
});

// protects=U2-17: when the list cannot be asked again after no answer, nothing more is sent until it has been, for several bills as for one;
// fails_when=a command is sent while the list has not been refreshed, by the button, by a submit or after Cancel or Escape, or Refresh the list does not bring the confirmation back to work;
// no_claim=answers are stubbed; three bills by check; the list fails once.
test("after no answer and a list that cannot be asked again, several bills wait too", async () => {
  const bills = [bill(2, "approved"), bill(4, "approved"), bill(5, "approved")];
  let lists = 0;
  let payments = 0;
  const { calls } = stubFetch({
    [LIST]: () => {
      lists += 1;
      return lists === 2
        ? json(500, { detail: "Server error" })
        : json(200, page(bills));
    },
    [SUMMARY]: () => json(200, summaryOf(bills)),
    ...PLENTY,
    [PAY]: () => {
      payments += 1;
      return payments === 1 ? noAnswer() : refusal(409, "insufficient_cash");
    },
  });
  await payAllByCheck(3, bills[0] as Bill);

  await confirm("Record 3 payments");

  const alert = await within(confirmation()).findByRole("alert");
  expect(alert.textContent).toBe(
    "0 of 3 bills were paid. LS-2025-002: The result is not known. The list could not be refreshed. 2 bills were not sent.Refresh the list",
  );
  const submit = within(confirmation()).getByRole("button", {
    name: "Record 3 payments",
  }) as HTMLButtonElement;
  expect(submit.disabled).toBe(true);
  fireEvent.submit(submit.closest("form") as HTMLFormElement);
  await pressEscape();
  await settled();
  expect(isOpen()).toBe(true);
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(1);

  await confirm("Refresh the list");
  await vi.waitFor(() =>
    expect(within(confirmation()).getByRole("alert").textContent).toBe(
      `0 of 3 bills were paid. LS-2025-002: ${UNKNOWN} 2 bills were not sent.`,
    ),
  );
  expect(lists).toBe(3);
  await vi.waitFor(() => expect(submit.disabled).toBe(false));
  // The three are still there with their numbers, and go out again: the
  // first under the key it had.
  expect(numbering().rows).toHaveLength(3);
  await userEvent.click(submit);
  await vi.waitFor(async () =>
    expect(await sentTo(calls, PAY_PATH)).toHaveLength(2),
  );
  const sent = await sentTo(calls, PAY_PATH);
  expect(sent[1]?.payload).toEqual(sent[0]?.payload);
  expect(sent[1]?.idempotency_key).toBe(sent[0]?.idempotency_key);
});

// protects=what the page holds is one association's: a confirmation opened for the bills of one association, and the ticks made there, are not carried to another association shown at the same route;
// fails_when=a confirmation is still open, or a tick still counted, once the route shows another association's bills;
// no_claim=answers are stubbed; the page is taken from one association to the other by a link the test puts beside it, as the browser's history can take it.
test("another association starts afresh, with no confirmation and no tick carried over", async () => {
  const otherId = "01960000-0000-7000-8000-0000000000a2";
  const otherList = `GET /api/associations/${otherId}/bills`;
  const theirs = bill(7, "approved");
  stubFetch({
    ...reads(() => [OPEN, APPROVED]),
    [otherList]: () => json(200, page([theirs])),
    [`${otherList}/summary`]: () => json(200, summaryOf([theirs])),
  });
  queryClient.setQueryData(SESSION_KEY, staff("accountant"));
  renderAt(
    PAGE,
    <Routes>
      <Route
        path="/associations/:associationId/bills"
        element={
          <>
            <Link to={`/associations/${otherId}/bills`}>
              Another association
            </Link>
            <Bills />
          </>
        }
      />
    </Routes>,
  );
  await rowOf(OPEN);
  await userEvent.click(screen.getByRole("checkbox", { name: "Choose all" }));
  await userEvent.click(screen.getByRole("button", { name: "Pay 1 bill" }));
  expect(isOpen()).toBe(true);

  await userEvent.click(
    screen.getByRole("link", { name: "Another association" }),
  );

  // The other association's list, with nothing open and nothing ticked.
  await rowOf(theirs);
  expect(isOpen()).toBe(false);
  expect(
    (screen.getAllByRole("checkbox") as HTMLInputElement[]).map(
      (box) => box.checked,
    ),
  ).toEqual([false, false]);
  expect(
    buttonsIn(
      screen.getByLabelText("Status").closest(".filters") as HTMLElement,
    ),
  ).toEqual([]);
});

// --- One set of words (docs/specs/u3-one-set-of-words.md) ----------------

// protects=U3-10 and U3-11: a bill reads what it waits for, "To approve" and "To pay" in amber since a person must act and "Paid" in green, and every choice of Status reads as its state reads and asks the server with the value it always sent, the one in the address among them;
// fails_when=a bill that waits is drawn blue or reads "Open" or "Approved", a paid one is not green, a choice reads another state's words, "To pay" asks with `status=paid` or any choice sends its words, or `?status=open` in the address shows other bills than those to approve;
// no_claim=the answers are stubbed; that the server gives each choice its bills is the server's tests'.
test("each choice of Status reads its state's words and asks with the stored value", async () => {
  const all = [OPEN, APPROVED, PAID];
  const { seen } = stubFetch({
    [LIST]: (request) => {
      const status = new URL(request.url).searchParams.get("status");
      return json(
        200,
        page(
          all.filter((one) =>
            status === null
              ? true
              : status === "waiting"
                ? one.status !== "paid"
                : one.status === status,
          ),
        ),
      );
    },
    [SUMMARY]: () => json(200, summaryOf(all)),
  });
  // The address names the bills to approve, as a link of Work does.
  const first = renderPage(ADMIN, `${PAGE}?status=open`);
  const select = () => screen.getByLabelText("Status") as HTMLSelectElement;
  expect(statusOf(await rowOf(OPEN))).toBe("To approve");
  expect(listRows()).toHaveLength(1);
  expect(select().value).toBe("open");
  expect(select().selectedOptions[0]?.textContent).toBe("To approve");
  first.unmount();
  queryClient.clear();

  // With no status in the address: the bills that are not paid yet.
  renderPage();
  await rowOf(OPEN);
  expect(select().selectedOptions[0]?.textContent).toBe("Unpaid");
  expect(listRows().map((row) => statusOf(row))).toEqual([
    "To approve",
    "To pay",
  ]);
  expect(figures().map((figure) => figure[0])).toEqual([
    "Unpaid",
    "To approve",
    "To pay",
    "Overdue",
  ]);

  // Each choice, by its words: what the field then holds, and the bills
  // it shows.
  const choices: [string, string, string[]][] = [
    ["To approve", "open", ["To approve"]],
    ["To pay", "approved", ["To pay"]],
    ["Paid", "paid", ["Paid"]],
    ["All", "all", ["To approve", "To pay", "Paid"]],
  ];
  for (const [words, value, shown] of choices) {
    await userEvent.selectOptions(
      select(),
      within(select()).getByRole("option", { name: words }),
    );
    await vi.waitFor(() =>
      expect(listRows().map((row) => statusOf(row))).toEqual(shown),
    );
    expect(select().value, words).toBe(value);
  }
  // Under All, the three pills: amber where a person must act. A row's
  // status is its last pill, since the first can be the mark of its due
  // day.
  expect(
    listRows().map((row) => {
      const pill = Array.from(row.querySelectorAll(".pill")).at(-1);
      return [pill?.textContent, pill?.className];
    }),
  ).toEqual([
    ["To approve", "pill amber"],
    ["To pay", "pill amber"],
    ["Paid", "pill green"],
  ]);
  // What was asked: the stored values, in the order of the choices. No
  // choice sent its words, and none another's value.
  expect(listRequests(seen())).toEqual([
    `${LIST}?status=open&limit=50&on=2026-12-15`,
    WAITING,
    `${LIST}?status=open&limit=50&on=2026-12-15`,
    `${LIST}?status=approved&limit=50&on=2026-12-15`,
    `${LIST}?status=paid&limit=50&on=2026-12-15`,
    `${LIST}?limit=50&on=2026-12-15`,
  ]);
  expect(seen().join(" ")).not.toMatch(/To%20|To\+|Unpaid/);
});

// --- The vendors' records (docs/specs/v2-vendor-records.md, V2-29, V2-36) ---

type Standing = NonNullable<Bill["vendor"]["standing"]>;

/** A bill whose vendor has that standing, under a name of its own. */
function billOfVendor(
  number: number,
  status: Bill["status"],
  name: string,
  standing: Standing | null,
  changes: Partial<Bill> = {},
): Bill {
  return bill(number, status, {
    vendor: {
      id: `01960000-0000-7000-8000-0000000000c${number}`,
      name,
      standing,
    },
    ...changes,
  });
}

const NOT_REFUSED_ONE =
  "1 bill here is for a vendor that is not in good standing. The payment is not refused.";
const NOT_REFUSED_TWO =
  "2 bills here are for vendors that are not in good standing. The payments are not refused.";

/** The vendor's cell of each row of the list: its text, and the tag and
 * the class of each element it holds. */
function vendorCells(): [string, string[]][] {
  return listRows().map((row) => {
    const cell = row.querySelector("a.row-link")?.closest("td") as HTMLElement;
    return [
      cell.textContent ?? "",
      Array.from(
        cell.children,
        (child) => `${child.tagName.toLowerCase()}.${child.className}`,
      ),
    ];
  });
}

/** The first cell of each bill's row of the confirmation. */
function confirmedVendors(): [string, string[]][] {
  const rows = confirmation().querySelectorAll(
    "table.confirmation-bills tbody tr",
  );
  return Array.from(rows, (row) => {
    const cell = row.children[0] as HTMLElement;
    return [
      cell.textContent ?? "",
      Array.from(cell.children, (child) => child.className),
    ];
  });
}

// protects=V2-29: a bill whose vendor is not in good standing carries the standing's amber pill after the vendor's link, with the words the one table gives it and the answer's own number of days; a bill whose vendor is in good standing, or has a null standing, or has none in the answer at all, has its cell as it was;
// fails_when=the mark is missing, stands before the link or in another cell, has other words or another colour, a vendor in good standing or with no standing gains an element or a word, or the status pill of a row changes;
// no_claim=seven bills of seven vendors, answered by the test; the standing itself is the server's to work out.
test("a bill's row carries its vendor's mark after the link, and no other row changes", async () => {
  const noStanding = billOfVendor(5, "paid", "No Standing Paving", null);
  // An answer of before this piece: the vendor has no `standing` at all.
  const { standing: _, ...bare } = noStanding.vendor;
  const bills = [
    billOfVendor(1, "open", "No Form Pest Control", {
      state: "no_tax_form",
      soon_days: 30,
    }),
    billOfVendor(2, "approved", "Soon Pool Care", {
      state: "insurance_expiring",
      soon_days: 45,
    }),
    billOfVendor(3, "approved", "Good Plumbing", {
      state: "good",
      soon_days: 30,
    }),
    billOfVendor(4, "paid", "Lapsed Roofing", {
      state: "license_expired",
      soon_days: 30,
    }),
    { ...noStanding, vendor: bare as Bill["vendor"] },
    // The two of docs/specs/v3-insurance-required.md.
    billOfVendor(6, "open", "Bare Roofing", {
      state: "insurance_missing",
      soon_days: 30,
    }),
    billOfVendor(7, "approved", "Low Paving", {
      state: "insurance_below",
      soon_days: 30,
    }),
  ];
  stubFetch({ ...reads(() => bills) });
  renderPage(ADMIN, `${PAGE}?status=all`);
  await rowOf(bills[0] as Bill);

  expect(vendorCells()).toEqual([
    [
      "No Form Pest Control No tax form on file",
      ["a.row-link", "span.pill amber"],
    ],
    // The number is the answer's.
    [
      "Soon Pool Care Insurance expires within 45 days",
      ["a.row-link", "span.pill amber"],
    ],
    // In good standing, a null standing and no standing: the cell is the
    // link alone, as it was.
    ["Good Plumbing", ["a.row-link"]],
    ["Lapsed Roofing License expired", ["a.row-link", "span.pill amber"]],
    ["No Standing Paving", ["a.row-link"]],
    [
      "Bare Roofing No liability insurance on file",
      ["a.row-link", "span.pill amber"],
    ],
    [
      "Low Paving Insurance below what is required",
      ["a.row-link", "span.pill amber"],
    ],
  ]);
  // The link is the vendor's, with nothing after its id, and the pill
  // holds its words and nothing else.
  for (const [place, row] of listRows().entries()) {
    const link = row.querySelector("a.row-link");
    expect(link?.getAttribute("href")).toBe(
      `/vendors/${(bills[place] as Bill).vendor.id}`,
    );
  }
  for (const pill of document.querySelectorAll("table.bills .pill")) {
    expect(pill.children).toHaveLength(0);
  }
  // Each row's status is the pill it was: the last pill of the row.
  expect(
    listRows().map((row) => {
      const pills = row.querySelectorAll(".pill");
      const last = pills[pills.length - 1];
      return [last?.textContent, last?.className];
    }),
  ).toEqual([
    ["To approve", "pill amber"],
    ["To pay", "pill amber"],
    ["To pay", "pill amber"],
    ["Paid", "pill green"],
    ["Paid", "pill green"],
    ["To approve", "pill amber"],
    ["To pay", "pill amber"],
  ]);
  // Neither the words of good standing nor "Active" are written.
  expect(screen.queryByText("In good standing")).toBeNull();
});

// protects=V2-29: the confirmation shows the mark after the vendor's name, for approving and for paying; before a payment one line says how many bills here are for a vendor that is not in good standing and that the payment is not refused, in the singular and in the plural, between the table and the cash; it is not there when approving, and not when no bill carries a mark;
// fails_when=the mark is missing in the confirmation, the line is missing when paying a marked bill, stands after the cash or inside the table's card, has other words, counts a bill in good standing, or is shown when approving or when no bill here carries a mark;
// no_claim=answers are given by the test; nothing is sent in this test.
test("the confirmation carries the mark, and says before a payment that it is not refused", async () => {
  const noForm = { state: "no_tax_form", soon_days: 30 } as const;
  const bills = [
    billOfVendor(1, "open", "No Form Pest Control", noForm),
    billOfVendor(2, "approved", "No Form Pest Control", noForm, {
      vendor: {
        id: "01960000-0000-7000-8000-0000000000c1",
        name: "No Form Pest Control",
        standing: noForm,
      },
    }),
    billOfVendor(3, "approved", "Lapsed Roofing", {
      state: "insurance_expired",
      soon_days: 30,
    }),
    billOfVendor(4, "approved", "Good Plumbing", {
      state: "good",
      soon_days: 30,
    }),
  ];
  const [open, marked, , good] = bills as [Bill, Bill, Bill, Bill];
  stubFetch({ ...reads(() => bills), ...PLENTY });
  // An accountant may approve and pay, and approved none of these.
  renderPage(staff("accountant"));
  const note = () => confirmation().querySelector("p.standing-note");

  // Approving a marked bill: the mark after the name, and no line.
  await press(await rowOf(open), "Approve");
  expect(confirmedVendors()).toEqual([
    ["No Form Pest Control No tax form on file", ["pill amber"]],
  ]);
  expect(note()).toBeNull();
  expect(confirmation().textContent).not.toContain("not in good standing");
  await confirm("Cancel");

  // Paying one marked bill: the mark, and the line in the singular,
  // after the table's card and before the cash.
  await press(await rowOf(marked), "Pay");
  expect(confirmedVendors()).toEqual([
    ["No Form Pest Control No tax form on file", ["pill amber"]],
  ]);
  expect(note()?.textContent).toBe(NOT_REFUSED_ONE);
  expect(note()?.previousElementSibling?.className).toBe("table-card");
  expect(note()?.nextElementSibling?.className).toBe("cash-cards");
  expect(note()?.children).toHaveLength(0);
  // It stays where the cash is shown.
  setDate("Paid on", "2025-02-05");
  await balanceShown();
  expect(note()?.textContent).toBe(NOT_REFUSED_ONE);
  expect(note()?.nextElementSibling?.className).toBe("cash-cards");
  await confirm("Cancel");

  // Paying a bill whose vendor is in good standing: neither.
  await press(await rowOf(good), "Pay");
  expect(confirmedVendors()).toEqual([["Good Plumbing", []]]);
  expect(note()).toBeNull();
  // The confirmation's one pill is the mark of the bill's due day, in the
  // cell under **Due**; its first cell, the vendor's, holds none.
  const pills = Array.from(confirmation().querySelectorAll(".pill"));
  expect(pills.map((pill) => pill.textContent)).toEqual(["Overdue"]);
  const cells = confirmation().querySelectorAll(
    "table.confirmation-bills tbody tr td",
  );
  expect(pills[0]?.closest("td")).toBe(cells[2]);
  expect(cells[0]?.querySelector(".pill")).toBeNull();
  await confirm("Cancel");

  // Paying three, of which two carry a mark: the line in the plural,
  // which counts the bills and not the vendors in good standing.
  await payAll(3);
  expect(confirmedVendors()).toEqual([
    ["No Form Pest Control No tax form on file", ["pill amber"]],
    ["Lapsed Roofing Insurance expired", ["pill amber"]],
    ["Good Plumbing", []],
  ]);
  expect(note()?.textContent).toBe(NOT_REFUSED_TWO);
  await confirm("Cancel");
  expect(isOpen()).toBe(false);
});

// protects=V2-29: the mark warns and does not block: "Record payment" and "Record approval" are enabled exactly when they are for a bill with no mark, and the command sent for a marked bill holds the payload of today and no field more;
// fails_when=a button is disabled for a bill that carries a mark, a payment is held back until something about the vendor is done, or the payload gains a field, such as the vendor's standing or the day asked with;
// no_claim=one marked bill approved and one paid by check, answered by the test; that the server carries both out for such a vendor is `server/vendors/tests/test_does_not_block.py`'s.
test("a marked bill is approved and paid as any other, with today's payload", async () => {
  const noForm = { state: "no_tax_form", soon_days: 30 } as const;
  const open = billOfVendor(1, "open", "No Form Pest Control", noForm);
  const approved = billOfVendor(2, "approved", "Lapsed Roofing", {
    state: "license_expired",
    soon_days: 30,
  });
  let bills = [open, approved];
  const { calls } = stubFetch({
    ...reads(() => bills),
    ...PLENTY,
    [APPROVE]: () => {
      bills = [{ ...open, status: "approved" }, approved];
      return executed(APPROVED_RESULT);
    },
    [PAY]: () => {
      bills = bills.filter((item) => item.id !== approved.id);
      return executed(PAID_RESULT);
    },
  });
  renderPage(staff("accountant"));
  const button = (name: string) =>
    within(confirmation()).getByRole("button", { name }) as HTMLButtonElement;

  // Approving: enabled as it opens, as for any bill.
  await press(await rowOf(open), "Approve");
  expect(button("Record approval").disabled).toBe(false);
  setDate("Approved on", "2025-02-01");
  await confirm("Record approval");
  await vi.waitFor(() => expect(isOpen()).toBe(false));

  // Paying: disabled until the balance is shown, as for any bill, and
  // enabled from then on.
  await press(await rowOf(approved), "Pay");
  expect(button("Record payment").disabled).toBe(true);
  setDate("Paid on", "2025-02-05");
  await balanceShown();
  expect(button("Record payment").disabled).toBe(false);
  await userEvent.type(
    within(confirmation()).getByLabelText("Check number"),
    "1001",
  );
  expect(button("Record payment").disabled).toBe(false);
  await confirm("Record payment");
  await vi.waitFor(() => expect(isOpen()).toBe(false));

  // The payloads are those of today, and hold no field more.
  expect(
    (await sentTo(calls, APPROVE_PATH)).map((sent) => sent.payload),
  ).toEqual([{ bill_id: open.id, approved_on: "2025-02-01" }]);
  expect((await sentTo(calls, PAY_PATH)).map((sent) => sent.payload)).toEqual([
    {
      bill_id: approved.id,
      paid_date: "2025-02-05",
      amount_cents: 1250000,
      method: "check",
      check_number: 1001,
    },
  ]);
  for (const sent of [
    ...(await sentTo(calls, APPROVE_PATH)),
    ...(await sentTo(calls, PAY_PATH)),
  ]) {
    expect(Object.keys(sent).sort()).toEqual(["idempotency_key", "payload"]);
  }
});

// protects=V2-29 and V2-36: the list is asked with the day of the reader's own clock, and with no other: the page takes no day from its address, alone or beside a status, and its other requests are as they were;
// fails_when=the list is asked without `on`, with the `on` of the page's address or with another day, the summary is asked without that day, with another or with a parameter more, the cash gains a parameter, or the address's `on` changes what is listed;
// no_claim=answers are given by the test, which puts a fixed day in the place of today; a reader in another zone has another day, which `today.test.ts` holds.
test.each([
  ["", `${LIST}?status=waiting&limit=50&on=2026-12-15`],
  ["?on=2030-01-01", `${LIST}?status=waiting&limit=50&on=2026-12-15`],
  ["?on=2030-01-01&status=paid", `${LIST}?status=paid&limit=50&on=2026-12-15`],
  ["?status=all&on=2025-01-01", `${LIST}?limit=50&on=2026-12-15`],
  ["?on=not-a-day", `${LIST}?status=waiting&limit=50&on=2026-12-15`],
])(
  "the address %s asks the list with today's day and no other",
  async (search, asked) => {
    const { seen } = stubFetch({
      ...reads(() => [OPEN, APPROVED, PAID]),
      ...PLENTY,
    });
    renderPage(ADMIN, `${PAGE}${search}`);
    await screen.findByRole("table");

    // The list with the day, and the summary with that day and nothing
    // more. The cash, below, is asked with the day of payment and no other.
    expect(seen()).toEqual([asked, SUMMARY_ASKED]);
    expect(seen().join(" ")).not.toContain("2030");
    expect(seen().join(" ")).not.toContain("2025-01-01");
    // The cash is asked with the day of payment, as it was.
    if (search === "") {
      await press(await rowOf(APPROVED), "Pay");
      setDate("Paid on", "2025-02-05");
      await balanceShown();
      expect(seen().slice(2)).toEqual([`${CASH}?on=2025-02-05`]);
    }
  },
);

// --- Rows that name the thing (docs/specs/u5-rows-that-name-the-thing.md) ---

/**
 * Watches the page say that what waits has changed. Puts an answer under
 * the key of the shell's count, as a shell that was drawn would hold one,
 * and keeps, for each time the page invalidates that key, every request
 * that had been made by then.
 */
function watchWaiting(seenAll: () => string[]) {
  queryClient.setQueryData(WAITING_KEY, {
    work: 9,
    invoice_emails: 0,
    questionnaires: 0,
  });
  const said: string[][] = [];
  const invalidate = queryClient.invalidateQueries.bind(queryClient);
  vi.spyOn(queryClient, "invalidateQueries").mockImplementation(
    (filters, options) => {
      if (JSON.stringify(filters?.queryKey) === JSON.stringify(WAITING_KEY)) {
        said.push(seenAll());
      }
      return invalidate(filters, options);
    },
  );
  return {
    /** What had been asked each time the page said so. */
    said,
    stale: () => queryClient.getQueryState(WAITING_KEY)?.isInvalidated,
  };
}

// protects=U5-21 and Bills page rules 1 and 5: the count beside the side links follows the Bills page: after a run of payments has ended the page says that what waits has changed, once for the run and only after its list was asked again, and sends nothing between two commands that it did not send before;
// fails_when=after a run of three payments the key of the shell's count is not invalidated, is invalidated more than once, or is invalidated before the list was asked again, as when the page says so after each payment; a request is made between two payments, the count's among them; the key is invalidated when a confirmation is opened, when the balance is shown, or when the page is first drawn; or the page itself asks the count;
// no_claim=answers are stubbed, each payment held until the test gives it, and no shell is drawn, so the invalidated key asks nothing here; that the shell then asks its reading once more is held by the shell's own test.
test("a run of three payments says once that what waits has changed, after the list was asked again", async () => {
  const { calls, seenAll, bills, waiting, carryOut } = threeToPay();
  renderPage(staff("accountant"));
  const { said, stale } = watchWaiting(seenAll);
  await rowOf(bills[0] as Bill);
  await payAll(3);
  setDate("Paid on", "2025-02-05");
  await userEvent.type(
    within(confirmation()).getByLabelText("First check number"),
    "2001",
  );
  await balanceShown();
  // Drawn, a confirmation opened and the balance shown: nothing is said.
  expect(said).toEqual([]);
  expect(stale()).toBe(false);
  const before = seenAll().length;

  await confirm("Record 3 payments");
  await vi.waitFor(() => expect(waiting).toHaveLength(1));
  await carryOut();
  await vi.waitFor(() => expect(waiting).toHaveLength(2));
  await settled();
  // Between two payments nothing is said and nothing is asked: every
  // request, the shell's reading among them, is one of the two payments.
  expect(said).toEqual([]);
  expect(stale()).toBe(false);
  expect(seenAll().slice(before)).toEqual([
    `POST ${PAY_PATH}`,
    `POST ${PAY_PATH}`,
  ]);
  await carryOut();
  await vi.waitFor(() => expect(waiting).toHaveLength(3));
  await settled();
  expect(said).toEqual([]);
  expect(seenAll().slice(before)).toEqual([
    `POST ${PAY_PATH}`,
    `POST ${PAY_PATH}`,
    `POST ${PAY_PATH}`,
  ]);
  await carryOut();

  await vi.waitFor(() => expect(isOpen()).toBe(false));
  await screen.findByText("3 bills paid.");
  await settled();
  // Once for the run of three, and only when the list had been asked
  // again after the last payment.
  expect(said).toHaveLength(1);
  expect(said[0]?.slice(before, before + 4)).toEqual([
    `POST ${PAY_PATH}`,
    `POST ${PAY_PATH}`,
    `POST ${PAY_PATH}`,
    WAITING,
  ]);
  expect(stale()).toBe(true);
  // What the page sent is what it sent before, and nothing for the count.
  expect(seenAll().slice(before)).toEqual([
    `POST ${PAY_PATH}`,
    `POST ${PAY_PATH}`,
    `POST ${PAY_PATH}`,
    WAITING,
    SUMMARY_ASKED,
  ]);
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(3);
});

// protects=U5-21: on the Bills page a run of approvals says that what waits has changed, once, also where it stopped part of the way with a bill approved; and a command that was refused, a confirmation that was cancelled and a run of which nothing was carried out say nothing;
// fails_when=after a run of approvals of which one was carried out before a refusal the key of the shell's count is not invalidated, or is invalidated more than once; the run that takes the rest up again does not say so once more when it has ended; or the key is invalidated by a confirmation that was opened and cancelled, or by an approval or a payment that was refused with nothing carried out;
// no_claim=answers are stubbed and no shell is drawn. The page says so where it asks its own list again: a refusal that says a bill has changed, and a payment with no answer, have the list asked again and so the count; neither is drawn here.
test("a run of approvals says so once, and a refusal and a cancel say nothing", async () => {
  const state = { bills: [OPEN, bill(5, "open"), bill(6, "open")] };
  let made = 0;
  let refuseAll = true;
  const { calls, seenAll } = stubFetch({
    ...reads(() => state.bills),
    [APPROVE]: async (request) => {
      made += 1;
      if (refuseAll || made === 3) {
        return refusal(409, "approved_before_invoice");
      }
      const id = await billOf(request);
      state.bills = state.bills.map((item) =>
        item.id === id
          ? {
              ...item,
              status: "approved" as const,
              approval: {
                approved_on: "2025-02-01",
                by: { ...BY_MANAGER, email: "manager2@alder.example.com" },
              },
            }
          : item,
      );
      return executed(APPROVED_RESULT);
    },
  });
  renderPage(staff("manager"));
  const { said, stale } = watchWaiting(seenAll);
  await rowOf(OPEN);
  const openThree = async () => {
    // The ticks stay when a confirmation is cancelled.
    if (screen.queryByRole("button", { name: "Approve 3 bills" }) === null) {
      await userEvent.click(
        screen.getByRole("checkbox", { name: "Choose all" }),
      );
    }
    await userEvent.click(
      screen.getByRole("button", { name: "Approve 3 bills" }),
    );
  };

  // A confirmation that is opened and cancelled sends nothing.
  await openThree();
  await confirm("Cancel");
  expect(isOpen()).toBe(false);
  expect(await sentTo(calls, APPROVE_PATH)).toEqual([]);
  expect(said).toEqual([]);

  // A run whose first approval is refused: nothing was carried out, the
  // list is not asked again, and nothing is said of what waits.
  await openThree();
  const before = seenAll().length;
  await confirm("Record 3 approvals");
  await within(confirmation()).findByRole("alert");
  await settled();
  expect(seenAll().slice(before)).toEqual([`POST ${APPROVE_PATH}`]);
  expect(said).toEqual([]);
  expect(stale()).toBe(false);

  // Sent again: the first is approved and the second refused. One was
  // carried out, so the list is asked again and the page says so, once.
  refuseAll = false;
  made = 1;
  await confirm("Record 3 approvals");
  await vi.waitFor(() =>
    expect(within(confirmation()).getByRole("alert").textContent).toMatch(
      /^1 of 3 bills was approved\./,
    ),
  );
  await settled();
  expect(said).toHaveLength(1);
  // By then the list had been asked again, after the three approvals.
  expect(said[0]?.slice(before, before + 4)).toEqual([
    `POST ${APPROVE_PATH}`,
    `POST ${APPROVE_PATH}`,
    `POST ${APPROVE_PATH}`,
    WAITING,
  ]);
  expect(stale()).toBe(true);

  // The two that are left are taken up again and both approved: the run
  // has ended, and the page says so once more.
  await confirm("Record 2 approvals");
  expect(await screen.findByText("3 bills approved.")).toBeTruthy();
  await settled();
  expect(said).toHaveLength(2);
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(5);
  expect(
    seenAll().filter((request) => request.includes("/api/work/waiting")),
  ).toEqual([]);
});

// --- When it is due (docs/specs/w1-when-it-is-due.md, W1-29 to W1-31, W1-44) ---

/** The parts of a cell: each element it holds, by its tag and its class,
 * with that element's text. */
function partsOf(cell: Element | null | undefined): [string, string][] {
  return Array.from(cell?.children ?? [], (child) => [
    `${child.tagName.toLowerCase()}.${child.className}`,
    child.textContent ?? "",
  ]);
}

/** The first cell of the bill in each row of the list, the cell of the
 * invoice day, counted from the row's end: a row has nine cells of the
 * bill, and one before them where the ticks are drawn. */
function dayCells(): (Element | undefined)[] {
  return listRows().map((row) => row.children[row.children.length - 9]);
}

/** The cell under **Due** of each bill's row of the confirmation. */
function confirmedDue(): (Element | undefined)[] {
  return Array.from(
    confirmation().querySelectorAll("table.confirmation-bills tbody tr"),
    (row) => row.children[2],
  );
}

/** The headings of the confirmation's table. */
function confirmedHeadings(): (string | null)[] {
  return within(confirmation())
    .getAllByRole("columnheader")
    .map((header) => header.textContent);
}

const DAY = "span.day-line";
const TERMS = "span.terms";
const MARK = "span.pill amber";

// protects=W1-29: a person who approves and pays sees under each bill's invoice day the day it is due, the terms in words, which say whether that day was given or is assumed, and an amber mark where the bill still waits past that day on the reader's own day; and the row is as wide as it was, with its status and its vendor's mark where they were;
// fails_when=the row or the table gains a cell or a heading, the heading does not read "Invoice date" and "Due", a part of the first cell is missing, out of order, joined with another in one element or drawn in another cell, the terms read "Net 30, the default" for a stored day or the words of a stored day for an assumed one, a bill due on the page's day or after it carries the mark, a paid bill carries it or loses its days or its terms, the mark has another class than `pill amber`, the status's cell holds another pill than its own or its pill is not the row's last, the vendor's cell changes, or the page puts the rows in another order than the answer's;
// no_claim=seven bills answered by the test on the fixed day 2026-12-15, drawn in jsdom, which lays nothing out: that the column is no wider and the row's button stays in view is the browser file's (W1-38).
test("a bill's row holds its due day, its terms and the mark under the invoice day, and gains no cell", async () => {
  const noForm = { state: "no_tax_form", soon_days: 30 } as const;
  // In the answer's order, which is neither by invoice day nor by due day.
  const bills = [
    // A day a person gave, fifteen days: one day past the page's day.
    bill(1, "approved", {
      invoice_date: "2026-11-29",
      due_date: "2026-12-14",
      due_stored: true,
    }),
    // A day nobody gave, past, of a vendor that carries a mark.
    billOfVendor(2, "open", "No Form Pest Control", noForm, {
      invoice_date: "2026-11-10",
      due_date: "2026-12-10",
    }),
    // A day a person gave that is the invoice day itself, past.
    bill(3, "open", {
      invoice_date: "2026-12-01",
      due_date: "2026-12-01",
      due_stored: true,
    }),
    // A day a person gave, thirty days: due on the page's day.
    bill(4, "approved", {
      invoice_date: "2026-11-15",
      due_date: "2026-12-15",
      due_stored: true,
    }),
    // A day nobody gave, due after the page's day.
    bill(5, "open", { invoice_date: "2026-12-10", due_date: "2027-01-09" }),
    // Paid, and long past the day nobody gave it.
    bill(6, "paid"),
    // Paid, past a day a person gave.
    bill(7, "paid", {
      invoice_date: "2026-11-01",
      due_date: "2026-11-16",
      due_stored: true,
    }),
  ];
  const firstCells: [string, string][][] = [
    [
      [DAY, "Nov 29, 2026"],
      [DAY, "Dec 14, 2026"],
      [TERMS, "Net 15"],
      [MARK, "Overdue"],
    ],
    [
      [DAY, "Nov 10, 2026"],
      [DAY, "Dec 10, 2026"],
      [TERMS, "Net 30, the default"],
      [MARK, "Overdue"],
    ],
    [
      [DAY, "Dec 1, 2026"],
      [DAY, "Dec 1, 2026"],
      [TERMS, "Due on receipt"],
      [MARK, "Overdue"],
    ],
    // Due on the page's day: not overdue.
    [
      [DAY, "Nov 15, 2026"],
      [DAY, "Dec 15, 2026"],
      [TERMS, "Net 30"],
    ],
    [
      [DAY, "Dec 10, 2026"],
      [DAY, "Jan 9, 2027"],
      [TERMS, "Net 30, the default"],
    ],
    // Paid: its two days and its terms, and no mark.
    [
      [DAY, "Jan 20, 2025"],
      [DAY, "Feb 19, 2025"],
      [TERMS, "Net 30, the default"],
    ],
    [
      [DAY, "Nov 1, 2026"],
      [DAY, "Nov 16, 2026"],
      [TERMS, "Net 15"],
    ],
  ];
  stubFetch({ ...reads(() => bills) });
  const view = renderPage(staff("admin"), `${PAGE}?status=all`);
  await rowOf(bills[0] as Bill);

  // The table has the ten headings it had, and each row its ten cells.
  const headers = screen.getAllByRole("columnheader");
  expect(headers.map((header) => header.textContent)).toEqual([
    "",
    "Invoice date Due",
    "Vendor",
    "Invoice number",
    "Description",
    "Account",
    "Fund",
    "Amount",
    "Status",
    "Action",
  ]);
  // The heading's second line is an element of its own.
  expect(partsOf(headers[1])).toEqual([["span.heading-second", "Due"]]);
  expect(headers[1]?.firstChild?.textContent).toBe("Invoice date ");
  expect(listRows().map((row) => row.children.length)).toEqual(
    bills.map(() => 10),
  );
  // The rows stand in the answer's order: the page sorts nothing.
  expect(listRows().map((row) => row.children[3]?.textContent)).toEqual(
    bills.map((item) => item.invoice_number),
  );

  // The first cell of the bill: the invoice day, the due day, the terms
  // and the mark, in order, each in an element of its own, and nothing
  // else.
  expect(dayCells().map(partsOf)).toEqual(firstCells);
  for (const cell of dayCells()) {
    expect(cell?.textContent).toBe(
      partsOf(cell)
        .map(([, text]) => text)
        .join(""),
    );
  }
  // No other cell of a row holds a day's line or the terms.
  expect(document.querySelectorAll("table.bills .day-line")).toHaveLength(14);
  expect(document.querySelectorAll("table.bills .terms")).toHaveLength(7);

  // The status's cell holds its one pill, which is the last of the row.
  expect(
    listRows().map((row) => {
      const status = row.children[row.children.length - 2];
      const pills = Array.from(status?.querySelectorAll(".pill") ?? []);
      const last = Array.from(row.querySelectorAll(".pill")).at(-1);
      return [pills.length, pills[0] === last, last?.textContent];
    }),
  ).toEqual([
    [1, true, "To pay"],
    [1, true, "To approve"],
    [1, true, "To approve"],
    [1, true, "To pay"],
    [1, true, "To approve"],
    [1, true, "Paid"],
    [1, true, "Paid"],
  ]);
  // The vendor's cell is the name, and a vendor's mark where there is one.
  expect(vendorCells()).toEqual([
    ["Evergreen Landscaping", ["a.row-link"]],
    [
      "No Form Pest Control No tax form on file",
      ["a.row-link", "span.pill amber"],
    ],
    ["Evergreen Landscaping", ["a.row-link"]],
    ["Evergreen Landscaping", ["a.row-link"]],
    ["Evergreen Landscaping", ["a.row-link"]],
    ["Evergreen Landscaping", ["a.row-link"]],
    ["Evergreen Landscaping", ["a.row-link"]],
  ]);
  // The marks of what is overdue: three, and no other pill reads so.
  expect(
    Array.from(document.querySelectorAll("table.bills .pill"))
      .filter((pill) => pill.textContent === "Overdue")
      .map((pill) => pill.className),
  ).toEqual(["pill amber", "pill amber", "pill amber"]);
  view.unmount();
  queryClient.clear();

  // A role that is offered no ticks: nine headings and nine cells, and
  // the first cell of each row is the one of the two days.
  stubFetch({ ...reads(() => bills) });
  renderPage(staff("read_only"), `${PAGE}?status=all`);
  await rowOf(bills[0] as Bill);
  const quiet = screen.getAllByRole("columnheader");
  expect(quiet).toHaveLength(9);
  expect(quiet[0]?.textContent).toBe("Invoice date Due");
  expect(listRows().map((row) => row.children.length)).toEqual(
    bills.map(() => 9),
  );
  expect(listRows().map((row) => partsOf(row.children[0]))).toEqual(firstCells);
});

// protects=W1-30: the figure of what is overdue is of the reader's own day, and of the day the list beside it is of: the summary is asked with that day, read once for the two requests, and the page takes no day from its address; four figures stand in order, the fourth with the answer's amount and count;
// fails_when=the summary is asked with no `on`, with another day than the list's, with the address's `on` or with a parameter more, the day is read once for the list and again for the summary, the fourth figure is missing, misnamed, out of its place, shows another figure's amount or count, writes one bill in the plural or nothing for none, a fourth figure is made up for an answer that holds none, or drawing the page and its figures says that what waits has changed;
// no_claim=answers are stubbed: that the server counts what is overdue by the one rule is `server/ledger/tests/test_due_day.py`'s, and that the figure equals the rows that carry the mark is the browser file's (W1-38). When the page says that what waits has changed is held by the two tests above this section, which pass with a due day in every bill.
test("the summary is asked with the page's day, and the fourth figure is what is overdue", async () => {
  const summary = (overdue: Summary["overdue"]): Summary => ({
    open: { count: 1, amount_cents: 125000 },
    approved: { count: 24, amount_cents: 3786486 },
    waiting: { count: 25, amount_cents: 3911486 },
    overdue,
  });
  let answered = summary({ count: 1, amount_cents: 90000 });
  const stub = () =>
    stubFetch({
      [LIST]: () => json(200, page([OPEN, APPROVED])),
      [SUMMARY]: () => json(200, answered),
      ...PLENTY,
    });

  // One bill is overdue: its amount and its count, in the singular.
  const first = stub();
  const view = renderPage();
  const { said, stale } = watchWaiting(first.seenAll);
  await rowOf(OPEN);
  expect(first.seen()).toEqual([WAITING, SUMMARY_ASKED]);
  expect(figures()).toEqual([
    ["Unpaid", "39,114.86", "25 bills"],
    ["To approve", "1,250.00", "1 bill"],
    ["To pay", "37,864.86", "24 bills"],
    ["Overdue", "900.00", "1 bill"],
  ]);
  // Drawn with its figures and its marks, and a confirmation to pay
  // opened and cancelled: nothing is said of what waits.
  await press(await rowOf(APPROVED), "Pay");
  expect(confirmedHeadings()).toContain("Due");
  await confirm("Cancel");
  expect(said).toEqual([]);
  expect(stale()).toBe(false);
  view.unmount();
  queryClient.clear();

  // Nothing is overdue: a zero is written out, and no bill is "0 bills".
  answered = summary({ count: 0, amount_cents: 0 });
  stub();
  const none = renderPage();
  await rowOf(OPEN);
  expect(figures()[3]).toEqual(["Overdue", "0.00", "0 bills"]);
  none.unmount();
  queryClient.clear();

  // An answer that holds no such figure: three figures, and none made up.
  answered = summary(null);
  stub();
  const bare = renderPage();
  await rowOf(OPEN);
  expect(figures().map((figure) => figure[0])).toEqual([
    "Unpaid",
    "To approve",
    "To pay",
  ]);
  bare.unmount();
  queryClient.clear();

  // An `on` in the page's own address is not read: both are asked with
  // the reader's day.
  answered = summary({ count: 9, amount_cents: 1137299 });
  const addressed = stub();
  const other = renderPage(ADMIN, `${PAGE}?on=2030-01-01`);
  await rowOf(OPEN);
  expect(addressed.seen()).toEqual([WAITING, SUMMARY_ASKED]);
  expect(addressed.seen().join(" ")).not.toContain("2030");
  expect(figures()[3]).toEqual(["Overdue", "11,372.99", "9 bills"]);
  other.unmount();
  queryClient.clear();

  // The day is read once for the two requests: with a clock that gives a
  // later day each time it is asked, the list and the summary still name
  // one day.
  let asked = 0;
  vi.spyOn(times, "readersDay").mockImplementation(() => {
    asked += 1;
    return `2026-12-${String(14 + asked).padStart(2, "0")}`;
  });
  const moving = stub();
  renderPage();
  await rowOf(OPEN);
  const days = moving
    .seen()
    .map((request) => new URL(`http://x${request.split(" ")[1]}`).searchParams);
  expect(days).toHaveLength(2);
  expect(days.map((query) => query.getAll("on").length)).toEqual([1, 1]);
  expect(days[0]?.get("on")).toBe("2026-12-15");
  expect(days[1]?.get("on")).toBe(days[0]?.get("on"));
  // The clock was asked again since, for the rows' marks: the check sees
  // a second reading where there is one.
  expect(asked).toBeGreaterThan(1);
});

// protects=W1-31 and the rule that a due day marks and never blocks: before a payment a person sees when each bill is due, with its terms and the mark where it waits past that day, in a column of its own after the invoice number; an approval, which pays nothing, has no such column; and the payment is offered, numbered and sent exactly as it was;
// fails_when=the confirmation to pay has no heading "Due" after "Invoice number", a bill's cell under it lacks its day in words, its terms as the list writes them or its mark, or holds a mark for a bill that is not overdue, the row of the total has no empty cell there, several bills by bank transfer have other than seven headings or "Reference" is not the last, the confirmation to approve gains the column, "Record payment" is disabled for an overdue bill when it is enabled for one that is not, a bill is numbered or sent with another's check number or reference, or the payload gains a field, such as the due day;
// no_claim=answers are stubbed, on the fixed day 2026-12-15, and jsdom lays nothing out: that the table stays inside its card with seven columns is the browser file's (W1-38).
test("the confirmation to pay shows each bill's due day under Due, and pays as it did", async () => {
  // Assumed and long past; a day a person gave, after the page's day; a
  // day a person gave that is the invoice day and the page's day.
  const late = bill(2, "approved");
  const later = bill(4, "approved", {
    invoice_date: "2026-12-06",
    due_date: "2027-01-05",
    due_stored: true,
  });
  const onTheDay = bill(5, "approved", {
    invoice_date: "2026-12-15",
    due_date: "2026-12-15",
    due_stored: true,
  });
  const toApprove = bill(1, "open");
  let bills = [toApprove, late, later, onTheDay];
  const { calls } = stubFetch({
    ...reads(() => bills),
    ...PLENTY,
    [PAY]: async (request) => {
      const id = await billOf(request);
      bills = bills.map((item) =>
        item.id === id ? { ...item, status: "paid" as const } : item,
      );
      return executed(PAID_RESULT);
    },
  });
  // An accountant may approve and pay, and approved none of these.
  renderPage(staff("accountant"));
  const button = (name: string) =>
    within(confirmation()).getByRole("button", { name }) as HTMLButtonElement;
  const lateDue: [string, string][] = [
    [DAY, "Feb 19, 2025"],
    [TERMS, "Net 30, the default"],
    [MARK, "Overdue"],
  ];
  const laterDue: [string, string][] = [
    [DAY, "Jan 5, 2027"],
    [TERMS, "Net 30"],
  ];

  // Approving an overdue bill: the confirmation is as it was, with no
  // column for the due day, no terms and no mark.
  await press(await rowOf(toApprove), "Approve");
  expect(confirmedHeadings()).toEqual([
    "Vendor",
    "Invoice number",
    "Account",
    "Fund",
    "Amount",
  ]);
  expect(confirmedRows()).toEqual([
    [
      "Evergreen Landscaping",
      "LS-2025-001",
      "6100 Landscaping",
      "Operating",
      "12,500.00",
    ],
    ["Total", "", "", "", "12,500.00"],
  ]);
  expect(confirmation().querySelector(".day-line, .terms, .pill")).toBeNull();
  await confirm("Cancel");

  // Paying one overdue bill: "Due" after "Invoice number", the bill's day
  // in words, its terms and its mark, and an empty cell in the total's row.
  await press(await rowOf(late), "Pay");
  expect(confirmedHeadings()).toEqual([
    "Vendor",
    "Invoice number",
    "Due",
    "Account",
    "Fund",
    "Amount",
  ]);
  expect(confirmedDue().map(partsOf)).toEqual([lateDue]);
  expect(confirmedRows()).toEqual([
    [
      "Evergreen Landscaping",
      "LS-2025-002",
      "Feb 19, 2025Net 30, the defaultOverdue",
      "6100 Landscaping",
      "Operating",
      "12,500.00",
    ],
    ["Total", "", "", "", "", "12,500.00"],
  ]);
  expect(
    confirmation().querySelector("table.confirmation-bills tfoot tr")
      ?.children[2]?.childNodes,
  ).toHaveLength(0);
  // "Record payment" is enabled exactly when it was: not before the
  // balance is shown, and from then on.
  expect(button("Record payment").disabled).toBe(true);
  setDate("Paid on", "2026-12-15");
  await balanceShown();
  expect(button("Record payment").disabled).toBe(false);
  await confirm("Cancel");

  // A bill that is not overdue is offered the same way, and has no mark.
  await press(await rowOf(later), "Pay");
  expect(confirmedDue().map(partsOf)).toEqual([laterDue]);
  expect(button("Record payment").disabled).toBe(true);
  setDate("Paid on", "2026-12-15");
  await balanceShown();
  expect(button("Record payment").disabled).toBe(false);
  await confirm("Cancel");

  // Three bills by check: seven headings, each bill's own day, terms and
  // mark, and each bill's own number in the last column.
  await payAll(3);
  expect(confirmedHeadings()).toEqual([
    "Vendor",
    "Invoice number",
    "Due",
    "Account",
    "Fund",
    "Amount",
    "Check number",
  ]);
  expect(confirmedDue().map(partsOf)).toEqual([
    lateDue,
    laterDue,
    // Due on the page's day: not overdue.
    [
      [DAY, "Dec 15, 2026"],
      [TERMS, "Due on receipt"],
    ],
  ]);
  expect(confirmedRows().at(-1)).toEqual([
    "Total",
    "",
    "",
    "",
    "",
    "37,500.00",
    "",
  ]);
  await userEvent.type(
    within(confirmation()).getByLabelText("First check number"),
    "2001",
  );
  expect(numbering().rows).toEqual([
    ["LS-2025-002", "2001"],
    ["LS-2025-004", "2002"],
    ["LS-2025-005", "2003"],
  ]);

  // By bank transfer: seven headings, "Reference" the last, and each
  // bill is sent with the reference of its own row and today's payload.
  await userEvent.selectOptions(
    within(confirmation()).getByLabelText("Method"),
    "Bank transfer",
  );
  expect(confirmedHeadings()).toEqual([
    "Vendor",
    "Invoice number",
    "Due",
    "Account",
    "Fund",
    "Amount",
    "Reference",
  ]);
  for (const [number, reference] of [
    ["LS-2025-005", "WIRE-5"],
    ["LS-2025-002", "WIRE-2"],
    ["LS-2025-004", "WIRE-4"],
  ] as const) {
    await userEvent.type(
      within(confirmation()).getByRole("textbox", {
        name: `Reference for ${number}`,
      }),
      reference,
    );
  }
  setDate("Paid on", "2026-12-15");
  await balanceShown();
  expect(button("Record 3 payments").disabled).toBe(false);
  await confirm("Record 3 payments");
  expect(await screen.findByText("3 bills paid.")).toBeTruthy();
  const sent = await sentTo(calls, PAY_PATH);
  expect(sent.map((body) => body.payload)).toEqual(
    [
      [late, "WIRE-2"],
      [later, "WIRE-4"],
      [onTheDay, "WIRE-5"],
    ].map(([item, reference]) => ({
      bill_id: (item as Bill).id,
      paid_date: "2026-12-15",
      amount_cents: 1250000,
      method: "ach",
      reference,
    })),
  );
  for (const body of sent) {
    expect(Object.keys(body).sort()).toEqual(["idempotency_key", "payload"]);
  }
});

// protects=W1-44: a day that is assumed says so on the page: of two bills of one invoice day and one due day, the one nobody gave a day reads "Net 30, the default" and the one a person gave that very day reads "Net 30", in the list and in the confirmation to pay, and the mark of what is overdue stands on either;
// fails_when=an assumed day is written without ", the default", a stored day of thirty days or of fifteen is written with it, the terms stand outside their `span.terms`, either of the two bills lacks "Overdue" on a day after their due day, or the confirmation to pay writes other terms than the list;
// no_claim=answers are stubbed: that the server sends `due_stored` false for a bill with no row and true for one given the default's own day is `server/ledger/tests/test_due_day.py::test_an_assumed_day_says_so`'s.
test("an assumed due day says so, and a stored day of the same days does not", async () => {
  // One invoice day and one due day, the default's: the first assumed,
  // the second given by a person. And a stored day of fifteen days.
  const assumed = bill(2, "approved");
  const given = bill(4, "approved", { due_stored: true });
  const fifteen = bill(5, "open", { due_date: "2025-02-04", due_stored: true });
  expect([assumed.due_date, assumed.due_stored]).toEqual(["2025-02-19", false]);
  expect([given.invoice_date, given.due_date]).toEqual([
    assumed.invoice_date,
    assumed.due_date,
  ]);
  const bills = [assumed, given, fifteen];
  stubFetch({ ...reads(() => bills), ...PLENTY });
  renderPage(staff("accountant"));
  await rowOf(assumed);

  const terms = (cells: (Element | undefined)[]) =>
    cells.map((cell) =>
      Array.from(cell?.querySelectorAll("span.terms") ?? [], (part) => [
        part.textContent,
        part.children.length,
      ]),
    );
  const marks = (cells: (Element | undefined)[]) =>
    cells.map((cell) =>
      Array.from(cell?.querySelectorAll(".pill") ?? [], (pill) => [
        pill.textContent,
        pill.className,
      ]),
    );
  // In the list: each in its `span.terms`, which holds the words alone.
  expect(terms(dayCells())).toEqual([
    [["Net 30, the default", 0]],
    [["Net 30", 0]],
    [["Net 15", 0]],
  ]);
  // The fixed day is after all three due days: each carries the mark.
  expect(marks(dayCells())).toEqual([
    [["Overdue", "pill amber"]],
    [["Overdue", "pill amber"]],
    [["Overdue", "pill amber"]],
  ]);
  // No row writes "the default" for a day a person gave, and the words
  // stand nowhere but in the terms of the assumed one.
  const table = document.querySelector("table.bills");
  expect(table?.textContent?.split("the default")).toHaveLength(2);
  for (const [place, row] of listRows().entries()) {
    expect(row.textContent?.includes("the default"), `row ${place}`).toBe(
      !(bills[place] as Bill).due_stored,
    );
  }

  // The confirmation to pay the two writes the same two under Due.
  await payAll(2);
  expect(confirmedHeadings()[2]).toBe("Due");
  expect(terms(confirmedDue())).toEqual([
    [["Net 30, the default", 0]],
    [["Net 30", 0]],
  ]);
  expect(marks(confirmedDue())).toEqual([
    [["Overdue", "pill amber"]],
    [["Overdue", "pill amber"]],
  ]);
  expect(confirmedDue().map(partsOf)).toEqual([
    [
      [DAY, "Feb 19, 2025"],
      [TERMS, "Net 30, the default"],
      [MARK, "Overdue"],
    ],
    [
      [DAY, "Feb 19, 2025"],
      [TERMS, "Net 30"],
      [MARK, "Overdue"],
    ],
  ]);
});

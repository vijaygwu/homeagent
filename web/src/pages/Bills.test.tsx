import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { Associations } from "./Associations";
import { Bills } from "./Bills";

type Bill = components["schemas"]["BillOut"];
type Role = StaffUser["role"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PAGE = `/associations/${ASSOCIATION_ID}/bills`;
const LIST_PATH = `/api/associations/${ASSOCIATION_ID}/bills`;
const LIST = `GET ${LIST_PATH}`;
const APPROVE_PATH = "/api/commands/approve_vendor_bill";
const PAY_PATH = "/api/commands/pay_vendor_bill";
const APPROVE = `POST ${APPROVE_PATH}`;
const PAY = `POST ${PAY_PATH}`;

const CHANGED = "This bill has changed. The list has been refreshed.";
const UNKNOWN = "The result is not known. The list has been refreshed.";
const NOT_SAVED = "Could not save. Try again.";

const ROLES: Role[] = ["admin", "manager", "accountant", "read_only"];

/** A staff member with `role`, each with an id of their own. */
function staff(role: Role, number = ROLES.indexOf(role) + 1): StaffUser {
  return {
    ...ADMIN,
    id: `01960000-0000-7000-8000-00000000000${number}`,
    email: `${role}${number}@alder.example.com`,
    role,
  };
}

const BY_MANAGER = { type: "staff", id: staff("manager").id } as const;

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
  };
}

const OPEN = bill(1, "open");
const APPROVED = bill(2, "approved");
const PAID = bill(3, "paid");

function page(items: Bill[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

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

function buttonsIn(row: HTMLElement): string[] {
  return within(row)
    .queryAllByRole("button")
    .map((button) => button.textContent ?? "");
}

function cellTexts(row: HTMLElement): string[] {
  return within(row)
    .getAllByRole("cell")
    .map((cell) => cell.textContent ?? "");
}

function setDate(row: HTMLElement, label: string, value: string) {
  fireEvent.change(within(row).getByLabelText(label), { target: { value } });
}

async function press(row: HTMLElement, name: string) {
  await userEvent.click(within(row).getByRole("button", { name }));
}

/** Open the pay form of a row and fill it for a check. */
async function fillCheck(row: HTMLElement, paidOn: string, checkNumber = "") {
  if (!within(row).queryByLabelText("Paid on")) {
    await press(row, "Pay");
  }
  setDate(row, "Paid on", paidOn);
  if (checkNumber !== "") {
    await userEvent.type(
      within(row).getByLabelText("Check number"),
      checkNumber,
    );
  }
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

function executed(result: unknown) {
  return json(200, {
    outcome: "executed",
    audit_id: "01960000-0000-7000-8000-0000000000d1",
    result,
  });
}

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

// protects=a person sees only the actions their role may take, and a refusal is explained;
// fails_when=a button shows to the wrong role or on the wrong status, or a refusal shows no message;
// no_claim=requests are stubbed.
test("test_bills_page_actions", async () => {
  // Per role: the buttons on an open, an approved and a paid bill.
  const offered: Record<Role, string[][]> = {
    admin: [["Approve"], ["Pay"], []],
    manager: [["Approve"], [], []],
    accountant: [["Approve"], ["Pay"], []],
    read_only: [[], [], []],
  };
  for (const role of ROLES) {
    stubFetch({ [LIST]: () => json(200, page([OPEN, APPROVED, PAID])) });
    const view = renderPage(staff(role));
    const rows = [await rowOf(OPEN), await rowOf(APPROVED), await rowOf(PAID)];
    expect(rows.map(buttonsIn), role).toEqual(offered[role]);
    expect(rows.map((row) => cellTexts(row)[6])).toEqual([
      "Open",
      "Approved",
      "Paid",
    ]);
    // No form is open and nothing is said until a person acts.
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByLabelText("Approved on")).toBeNull();
    expect(screen.queryByLabelText("Paid on")).toBeNull();
    view.unmount();
    queryClient.clear();
  }

  // Each refusal is explained in the row it happened in. The last column
  // says whether the list is fetched again.
  const refusals: ["approve" | "pay", number, string, string, boolean][] = [
    [
      "pay",
      409,
      "same_person",
      "The person who approved a bill cannot pay it.",
      false,
    ],
    [
      "pay",
      409,
      "insufficient_cash",
      "The account does not hold enough cash on that date.",
      false,
    ],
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
      [APPROVE]: () => refusal(status, code),
      [PAY]: () => refusal(status, code),
    });
    const view = renderPage();
    const row = await rowOf(action === "approve" ? OPEN : APPROVED);
    const other = await rowOf(action === "approve" ? APPROVED : OPEN);
    if (action === "approve") {
      await press(row, "Approve");
      await press(row, "Record approval");
    } else {
      await fillCheck(row, "2025-02-05", "1001");
      await press(row, "Record payment");
    }
    const alert = await within(row).findByRole("alert");
    expect(alert.textContent, code).toBe(message);
    expect(within(other).queryByRole("alert")).toBeNull();
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    await vi.waitFor(() =>
      expect(
        seen().filter((request) => request.startsWith(LIST)),
        code,
      ).toHaveLength(refetched ? 2 : 1),
    );
    view.unmount();
    queryClient.clear();
  }
});

// The table shows each bill's date, vendor, number, description, fund,
// amount and status, with money formatted from integer cents.
test("lists the bills with their fund, amount and status", async () => {
  const reserve: Bill = {
    ...bill(4, "paid"),
    invoice_date: "2025-02-10",
    description: "Roof repair",
    amount_cents: 90000000,
    fund: "reserve",
    vendor: {
      id: "01960000-0000-7000-8000-0000000000c2",
      name: "Summit Roofing",
    },
  };
  const { seen } = stubFetch({
    [LIST]: () => json(200, page([reserve, OPEN, APPROVED])),
  });
  renderPage(staff("read_only"));

  expect(await screen.findByText("Summit Roofing")).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Bills" })).toBeTruthy();
  expect(
    screen.getAllByRole("columnheader").map((header) => header.textContent),
  ).toEqual([
    "Invoice date",
    "Vendor",
    "Invoice number",
    "Description",
    "Fund",
    "Amount",
    "Status",
    "Action",
  ]);
  const [, ...rows] = screen.getAllByRole("row");
  expect(rows.map((row) => cellTexts(row))).toEqual([
    [
      "2025-02-10",
      "Summit Roofing",
      "LS-2025-004",
      "Roof repair",
      "Reserve",
      "900,000.00",
      "Paid",
      "",
    ],
    [
      "2025-01-20",
      "Evergreen Landscaping",
      "LS-2025-001",
      "January mowing",
      "Operating",
      "12,500.00",
      "Open",
      "",
    ],
    [
      "2025-01-20",
      "Evergreen Landscaping",
      "LS-2025-002",
      "January mowing",
      "Operating",
      "12,500.00",
      "Approved",
      "",
    ],
  ]);
  expect(seen()).toEqual([`${LIST}?limit=50`]);
  expect(
    screen.getByRole("link", { name: "Associations" }).getAttribute("href"),
  ).toBe("/associations");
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
  });
  renderPage();
  await rowOf(OPEN);
  const select = () => screen.getByLabelText("Status") as HTMLSelectElement;
  expect(select().value).toBe("");
  expect(
    within(select())
      .getAllByRole("option")
      .map((option) => option.textContent),
  ).toEqual(["All", "Open", "Approved", "Paid"]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();

  await userEvent.selectOptions(select(), "Approved");

  await rowOf(APPROVED);
  expect(screen.queryByText(OPEN.invoice_number)).toBeNull();
  expect(select().value).toBe("approved");
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  await rowOf(bill(5, "approved"));
  expect(screen.getAllByRole("row")).toHaveLength(3);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(seen()).toEqual([
    `${LIST}?limit=50`,
    `${LIST}?status=approved&limit=50`,
    `${LIST}?status=approved&limit=50&cursor=after-the-first`,
  ]);

  // Back to All: the list is asked for again, with no status.
  await userEvent.selectOptions(select(), "All");
  await rowOf(PAID);
  await vi.waitFor(() => expect(seen()).toHaveLength(4));
  expect(seen()[3]).toBe(`${LIST}?limit=50`);
});

// ?status= in the address picks the list; a value that is no status is
// ignored and never sent.
test("uses ?status= only when it names a status", async () => {
  const { seen } = stubFetch({ [LIST]: () => json(200, page([PAID])) });
  const first = renderPage(ADMIN, `${PAGE}?status=paid`);
  await rowOf(PAID);
  expect((screen.getByLabelText("Status") as HTMLSelectElement).value).toBe(
    "paid",
  );
  first.unmount();
  queryClient.clear();

  renderPage(ADMIN, `${PAGE}?status=overdue`);
  await rowOf(PAID);
  expect((screen.getByLabelText("Status") as HTMLSelectElement).value).toBe("");
  expect(seen()).toEqual([`${LIST}?status=paid&limit=50`, `${LIST}?limit=50`]);
});

// While the list is on its way the page says so; no bill, no ledger and a
// failed request each get their own words.
test("shows loading, empty, no-ledger and error states", async () => {
  let answer: ((response: Response) => void) | undefined;
  stubFetch({
    [LIST]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  const loading = renderPage();
  expect(screen.getByText("Loading bills…")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  await vi.waitFor(() => expect(answer).toBeDefined());
  answer?.(json(200, page([])));
  expect(await screen.findByText("No bills to show.")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  // The filter stays, so that another status can be chosen.
  expect(screen.getByLabelText("Status")).toBeTruthy();
  loading.unmount();
  queryClient.clear();

  stubFetch({ [LIST]: () => json(404, { detail: "not found" }) });
  const noLedger = renderPage();
  expect(
    await screen.findByText("This association has no ledger yet."),
  ).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByLabelText("Status")).toBeNull();
  noLedger.unmount();
  queryClient.clear();

  const fetches = stubFetch({
    [LIST]: () => json(500, { detail: "Server error" }),
  });
  renderPage();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load the bills.");
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByText("No bills to show.")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  await vi.waitFor(() => expect(fetches.seen()).toHaveLength(2));
});

// The approval form sends the date entered, and leaves approved_on out
// when the field is empty, so that the database dates the approval.
test("the approval form sends the date entered, or none", async () => {
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([OPEN, bill(6, "open")])),
    [APPROVE]: () => refusal(409, "approved_before_invoice"),
  });
  renderPage(staff("manager"));
  const dated = await rowOf(OPEN);
  const undated = await rowOf(bill(6, "open"));

  await press(dated, "Approve");
  // The form is in that row, with one field, which may be left empty.
  const field = within(dated).getByLabelText("Approved on") as HTMLInputElement;
  expect([field.type, field.required, field.value]).toEqual([
    "date",
    false,
    "",
  ]);
  expect(buttonsIn(dated)).toEqual(["Record approval", "Cancel"]);
  expect(buttonsIn(undated)).toEqual(["Approve"]);
  setDate(dated, "Approved on", "2025-02-01");
  await press(dated, "Record approval");
  await within(dated).findByRole("alert");

  await press(undated, "Approve");
  await press(undated, "Record approval");
  await within(undated).findByRole("alert");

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
    [LIST]: () => json(200, page(bills)),
    [APPROVE]: () => {
      bills = [{ ...bill(1, "approved") }, APPROVED];
      return executed({
        approval_id: "01960000-0000-7000-8000-0000000000e1",
        approved_on: "2025-02-01",
      });
    },
  });
  renderPage();
  const row = await rowOf(OPEN);

  await press(row, "Approve");
  setDate(row, "Approved on", "2025-02-01");
  await press(row, "Record approval");

  await vi.waitFor(() => expect(cellTexts(row)[6]).toBe("Approved"));
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);
  expect(seen()).toEqual([
    `${LIST}?limit=50`,
    `POST ${APPROVE_PATH}`,
    `${LIST}?limit=50`,
  ]);
  // The form is gone and nothing is said; an admin may now pay the bill.
  expect(within(row).queryByLabelText("Approved on")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(buttonsIn(row)).toEqual(["Pay"]);
});

// While a command is on its way the row's buttons are disabled, and a form
// submitted again all the same sends nothing more.
test("a row sends one command at a time", async () => {
  let answer: ((response: Response) => void) | undefined;
  let bills = [OPEN];
  const { calls } = stubFetch({
    [LIST]: () => json(200, page(bills)),
    [APPROVE]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  renderPage();
  const row = await rowOf(OPEN);
  await press(row, "Approve");
  const form = row.querySelector("form") as HTMLFormElement;

  await press(row, "Record approval");
  await vi.waitFor(() => expect(answer).toBeDefined());
  const buttons = within(row).getAllByRole("button") as HTMLButtonElement[];
  expect(
    buttons.map((button) => [button.textContent, button.disabled]),
  ).toEqual([
    ["Record approval", true],
    ["Cancel", true],
  ]);
  fireEvent.submit(form);
  fireEvent.submit(form);
  await settled();
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);

  bills = [bill(1, "approved")];
  answer?.(
    executed({
      approval_id: "01960000-0000-7000-8000-0000000000e1",
      approved_on: "2025-02-01",
    }),
  );
  await vi.waitFor(() => expect(buttonsIn(row)).toEqual(["Pay"]));
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);
  expect((within(row).getByRole("button") as HTMLButtonElement).disabled).toBe(
    false,
  );
});

// The pay form sends the bill's own amount, the date, and the field of the
// method chosen and not the other's.
test("the pay form sends the amount, the date and the method's field", async () => {
  const second = bill(7, "approved");
  const { calls } = stubFetch({
    [LIST]: () =>
      json(200, page([APPROVED, { ...second, amount_cents: 4100 }])),
    [PAY]: () => refusal(409, "insufficient_cash"),
  });
  renderPage(staff("accountant"));
  const byCheck = await rowOf(APPROVED);
  const byTransfer = await rowOf(second);

  await press(byCheck, "Pay");
  // Paid on is required and has no default; a check is the first method.
  const paidOn = within(byCheck).getByLabelText("Paid on") as HTMLInputElement;
  expect([paidOn.type, paidOn.required, paidOn.value]).toEqual([
    "date",
    true,
    "",
  ]);
  expect(
    within(within(byCheck).getByLabelText("Method"))
      .getAllByRole("option")
      .map((option) => option.textContent),
  ).toEqual(["Check", "Bank transfer"]);
  expect(within(byCheck).queryByLabelText("Reference")).toBeNull();
  expect(buttonsIn(byCheck)).toEqual(["Record payment", "Cancel"]);
  await fillCheck(byCheck, "2025-02-05", "1001");
  await press(byCheck, "Record payment");
  await within(byCheck).findByRole("alert");

  await press(byTransfer, "Pay");
  setDate(byTransfer, "Paid on", "2025-02-06");
  await userEvent.selectOptions(
    within(byTransfer).getByLabelText("Method"),
    "Bank transfer",
  );
  expect(within(byTransfer).queryByLabelText("Check number")).toBeNull();
  await userEvent.type(
    within(byTransfer).getByLabelText("Reference"),
    " ACH-2025-0206 ",
  );
  await press(byTransfer, "Record payment");
  await within(byTransfer).findByRole("alert");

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

// A pay form with no date sends nothing, and Cancel closes a form without
// a request.
test("an incomplete pay form sends nothing, and Cancel closes the form", async () => {
  const { seen } = stubFetch({
    [LIST]: () => json(200, page([OPEN, APPROVED])),
  });
  renderPage();
  const row = await rowOf(APPROVED);

  await press(row, "Pay");
  await press(row, "Record payment");
  await userEvent.type(within(row).getByLabelText("Check number"), "1001");
  await press(row, "Record payment");
  expect(within(row).getByLabelText("Paid on")).toBeTruthy();

  await press(row, "Cancel");
  expect(within(row).queryByLabelText("Paid on")).toBeNull();
  expect(buttonsIn(row)).toEqual(["Pay"]);
  const open = await rowOf(OPEN);
  await press(open, "Approve");
  await press(open, "Cancel");
  expect(buttonsIn(open)).toEqual(["Approve"]);
  expect(seen()).toEqual([`${LIST}?limit=50`]);
});

// A retry of the same form values goes out under the same idempotency key;
// an edited form is another submission and gets a new one.
test("a retry sends the same key and an edited form a new one", async () => {
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([APPROVED])),
    [PAY]: () => refusal(409, "insufficient_cash"),
  });
  renderPage();
  const row = await rowOf(APPROVED);
  await fillCheck(row, "2025-02-05", "1001");

  await press(row, "Record payment");
  await within(row).findByRole("alert");
  await press(row, "Record payment");
  await vi.waitFor(async () =>
    expect(await sentTo(calls, PAY_PATH)).toHaveLength(2),
  );
  await within(row).findByRole("alert");
  // The date is edited: another payload.
  setDate(row, "Paid on", "2025-02-06");
  await press(row, "Record payment");
  await vi.waitFor(async () =>
    expect(await sentTo(calls, PAY_PATH)).toHaveLength(3),
  );
  await within(row).findByRole("alert");
  // And edited back: the payload of the first two again, but the row's last
  // submission was the other one, so this is a new submission too.
  setDate(row, "Paid on", "2025-02-05");
  await press(row, "Record payment");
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

// A submission for another row in between does not change the first row's
// key, and two rows never share one.
test("a submission for another row leaves the first row's key alone", async () => {
  const other = bill(8, "approved");
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([APPROVED, other])),
    [PAY]: () => refusal(409, "insufficient_cash"),
  });
  renderPage();
  const first = await rowOf(APPROVED);
  const second = await rowOf(other);
  await fillCheck(first, "2025-02-05", "1001");
  await fillCheck(second, "2025-02-05", "1001");

  for (const row of [first, second, first]) {
    const before = (await sentTo(calls, PAY_PATH)).length;
    await press(row, "Record payment");
    await vi.waitFor(async () =>
      expect(await sentTo(calls, PAY_PATH)).toHaveLength(before + 1),
    );
    await within(row).findByRole("alert");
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
    [LIST]: () => json(200, page(bills)),
    [APPROVE]: () => {
      bills = [bill(1, "approved")];
      return executed({
        approval_id: "01960000-0000-7000-8000-0000000000e1",
        approved_on: "2025-02-01",
      });
    },
    [PAY]: () => refusal(409, "same_person"),
  });
  const accountant = staff("accountant");
  const view = renderPage(accountant);
  const row = await rowOf(OPEN);
  await press(row, "Approve");
  await press(row, "Record approval");
  await vi.waitFor(() => expect(buttonsIn(row)).toEqual(["Pay"]));
  await fillCheck(row, "2025-02-05", "1001");
  await press(row, "Record payment");
  await within(row).findByRole("alert");
  view.unmount();
  queryClient.clear();

  // Another accountant signs in and submits the very same payment.
  renderPage(staff("accountant", 7));
  const again = await rowOf(OPEN);
  await fillCheck(again, "2025-02-05", "1001");
  await press(again, "Record payment");
  await within(again).findByRole("alert");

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
// recorded: the row says the result is not known, the list is fetched
// again, the bill shows Paid, the form is gone, and nothing is sent twice.
test("a lost answer to a payment that was recorded shows the bill paid", async () => {
  let bills = [APPROVED];
  const { calls, seen } = stubFetch({
    [LIST]: () => json(200, page(bills)),
    [PAY]: () => {
      // The server recorded it; the answer never arrives.
      bills = [bill(2, "paid")];
      return noAnswer();
    },
  });
  renderPage();
  const row = await rowOf(APPROVED);
  await fillCheck(row, "2025-02-05", "1001");

  await press(row, "Record payment");

  const alert = await within(row).findByRole("alert");
  expect(alert.textContent).toBe(UNKNOWN);
  expect(cellTexts(row)[6]).toBe("Paid");
  expect(within(row).queryByLabelText("Paid on")).toBeNull();
  expect(buttonsIn(row)).toEqual([]);
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(1);
  expect(seen()).toEqual([
    `${LIST}?limit=50`,
    `POST ${PAY_PATH}`,
    `${LIST}?limit=50`,
  ]);
});

// The answer is lost and the payment had not been recorded: the bill still
// shows Approved, and the same form values, submitted again, go out under
// the same key.
test("a lost answer to a payment that was not recorded can be sent again", async () => {
  let bills = [APPROVED];
  let attempts = 0;
  const { calls } = stubFetch({
    [LIST]: () => json(200, page(bills)),
    [PAY]: () => {
      attempts += 1;
      if (attempts === 1) {
        return noAnswer();
      }
      bills = [bill(2, "paid")];
      return executed({
        payment_id: "01960000-0000-7000-8000-0000000000f1",
        entry_id: "01960000-0000-7000-8000-0000000000f2",
      });
    },
  });
  renderPage();
  const row = await rowOf(APPROVED);
  await fillCheck(row, "2025-02-05", "1001");

  await press(row, "Record payment");

  const alert = await within(row).findByRole("alert");
  expect(alert.textContent).toBe(UNKNOWN);
  expect(cellTexts(row)[6]).toBe("Approved");
  // The form is still there with what was entered.
  expect(
    (within(row).getByLabelText("Paid on") as HTMLInputElement).value,
  ).toBe("2025-02-05");
  expect(
    (within(row).getByLabelText("Check number") as HTMLInputElement).value,
  ).toBe("1001");
  const submit = within(row).getByRole("button", { name: "Record payment" });
  expect((submit as HTMLButtonElement).disabled).toBe(false);

  await userEvent.click(submit);

  await vi.waitFor(() => expect(cellTexts(row)[6]).toBe("Paid"));
  const sent = await sentTo(calls, PAY_PATH);
  expect(sent).toHaveLength(2);
  expect(sent[1]?.idempotency_key).toBe(sent[0]?.idempotency_key);
  expect(sent[1]?.payload).toEqual(sent[0]?.payload);
  expect(within(row).queryByRole("alert")).toBeNull();
});

// When the list cannot be fetched after a lost answer, nothing more is
// submitted for that row until it has been.
test("after a lost answer the row waits for the list to be fetched again", async () => {
  let listRequests = 0;
  const { calls } = stubFetch({
    [LIST]: () => {
      listRequests += 1;
      return listRequests === 2
        ? json(500, { detail: "Server error" })
        : json(200, page([APPROVED, OPEN]));
    },
    [PAY]: () => noAnswer(),
  });
  renderPage();
  const row = await rowOf(APPROVED);
  const other = await rowOf(OPEN);
  await fillCheck(row, "2025-02-05", "1001");

  await press(row, "Record payment");

  const alert = await within(row).findByRole("alert");
  expect(alert.textContent).toContain(
    "The result is not known. The list could not be refreshed.",
  );
  const submit = within(row).getByRole("button", {
    name: "Record payment",
  }) as HTMLButtonElement;
  expect(submit.disabled).toBe(true);
  await userEvent.click(submit);
  // Nor does the form send anything if it is submitted some other way.
  fireEvent.submit(submit.closest("form") as HTMLFormElement);
  await settled();
  expect(await sentTo(calls, PAY_PATH)).toHaveLength(1);
  expect(listRequests).toBe(2);
  // The rows are still there, and another row is not held up.
  expect(buttonsIn(other)).toEqual(["Approve"]);
  expect(
    (within(other).getByRole("button") as HTMLButtonElement).disabled,
  ).toBe(false);

  await press(row, "Refresh the list");

  await vi.waitFor(() =>
    expect(within(row).getByRole("alert").textContent).toBe(UNKNOWN),
  );
  expect(listRequests).toBe(3);
  expect(submit.disabled).toBe(false);
  expect(
    within(row).queryByRole("button", { name: "Refresh the list" }),
  ).toBeNull();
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
    [LIST]: () => json(200, page([OPEN, APPROVED])),
  });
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
});

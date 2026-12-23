// The invoice inbox's next step, where its agent stops (I2-24 to I2-29,
// I2-42 and the page's halves of I2-41 and I2-43 of
// docs/specs/i2-a-next-step-in-the-inbox.md), with stubbed answers: who is
// offered what, the form that records a bill by hand, every refusal in
// words, setting an email aside, the marks of a possible duplicate, a
// finished email, the chosen vendor's standing, and when the page says
// that what waits has changed.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { expect, test, vi } from "vitest";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { keyFor } from "../idempotency";
import { SESSION_KEY } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import { EMAIL, pillClass, standingState } from "../states";
import { ADMIN, json, renderAt, stubFetch } from "../test/helpers";
import { InvoiceInbox } from "./InvoiceInbox";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file.
vi.mock("../times", async (original) => ({
  ...(await original<typeof import("../times")>()),
  readersDay: () => "2026-12-15",
}));

type Schemas = components["schemas"];
type Email = Schemas["InvoiceEmailOut"];
type Detail = Schemas["InvoiceEmailDetailOut"];
type Proposal = Schemas["InvoiceProposalOut"];
type Bill = Schemas["InvoiceBillOut"];
type Handling = Schemas["InvoiceHandlingOut"];
type Options = Schemas["BillOptionsOut"];
type Other = Schemas["PossibleDuplicateOut"];
type Role = StaffUser["role"];

/**
 * The files of the page, read from the disk. The tests run in Node, whose
 * types the screens do not have, so the functions used are described
 * here. Vitest runs in `web/`.
 */
type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
function source(name: string): string {
  return node.process
    .getBuiltinModule("node:fs")
    .readFileSync(`${node.process.cwd()}/src/pages/${name}`, "utf8");
}

const LIST_PATH = "/api/invoice-emails";
const LIST = `GET ${LIST_PATH}`;
const OPTIONS_PATH = "/api/bill-options";
const RECORD_PATH = "/api/commands/record_vendor_invoice";
const RECORDED_PATH = "/api/commands/mark_email_recorded";
const SET_ASIDE_PATH = "/api/commands/mark_email_set_aside";
const DIFFERENT_PATH = "/api/commands/mark_emails_different";
const REJECT_PATH = "/api/commands/reject_proposal";
const APPROVE_PATH = "/api/commands/approve_proposal";
const RECORD = `POST ${RECORD_PATH}`;
const RECORDED = `POST ${RECORDED_PATH}`;
const SET_ASIDE = `POST ${SET_ASIDE_PATH}`;
const DIFFERENT = `POST ${DIFFERENT_PATH}`;
const REJECT = `POST ${REJECT_PATH}`;
// What the form asks when it opens: its choices, with the reader's day.
const ASKED_OPTIONS = `GET ${OPTIONS_PATH}?on=2026-12-15`;

const NOT_SAVED = "Could not save. Try again.";
const NOT_ALLOWED = "Your role cannot do this.";
const UNKNOWN = "The result is not known. The email has been fetched again.";
const KEY_HELD =
  "Something was already sent for this email. The email has been fetched again.";
const NOT_NAMED = "The bill was recorded. The email does not name it yet.";
const ROLES: Role[] = ["admin", "manager", "accountant", "read_only"];
const MAY: Role[] = ["admin", "manager", "accountant"];
// A body that holds every labelled line of a plain email: no field of the
// form is filled from it.
const BODY =
  "Bill to: Abbott Townhomes\nInvoice number: GW-77\nInvoice date: 2025-03-10\n\nMowing of the common areas\n\nAmount due: $1,250.00\n\nThank you for your business.\nGreenway Lawn Care";

const A1 = "01960000-0000-7000-8000-0000000000a1";
const A2 = "01960000-0000-7000-8000-0000000000a2";
const account = (number: number) =>
  `01960000-0000-7000-8000-00000000ac0${number}`;
const vendor = (number: number) =>
  `01960000-0000-7000-8000-00000000c00${number}`;

// The form's choices: two associations, the first with two funds, and
// nine vendors, one in each standing and one with none.
const OPTIONS: Options = {
  associations: [
    {
      id: A1,
      name: "Abbott Townhomes",
      funds: [
        {
          code: "operating",
          name: "Operating fund",
          accounts: [
            { id: account(1), code: "6100", name: "Landscaping" },
            { id: account(2), code: "6200", name: "Plumbing" },
          ],
        },
        {
          code: "reserve",
          name: "Reserve fund",
          accounts: [{ id: account(3), code: "7100", name: "Roofing" }],
        },
      ],
    },
    {
      id: A2,
      name: "Birch Court",
      funds: [
        {
          code: "operating",
          name: "Operating fund",
          accounts: [{ id: account(4), code: "6110", name: "Pool" }],
        },
      ],
    },
  ],
  vendors: [
    {
      id: vendor(1),
      name: "Greenway Lawn Care",
      standing: { state: "good", soon_days: 45 },
    },
    {
      id: vendor(2),
      name: "Harbor Roofing",
      standing: { state: "no_tax_form", soon_days: 45 },
    },
    {
      id: vendor(3),
      name: "Ironside Plumbing",
      standing: { state: "insurance_expiring", soon_days: 45 },
    },
    {
      id: vendor(4),
      name: "Juniper Paving",
      standing: { state: "license_expiring", soon_days: 45 },
    },
    {
      id: vendor(5),
      name: "Kestrel Electric",
      standing: { state: "insurance_expired", soon_days: 45 },
    },
    {
      id: vendor(6),
      name: "Larch Painting",
      standing: { state: "license_expired", soon_days: 45 },
    },
    { id: vendor(7), name: "Maple Pool Care", standing: null },
    {
      id: vendor(8),
      name: "Nettle Gutters",
      standing: { state: "insurance_missing", soon_days: 45 },
    },
    {
      id: vendor(9),
      name: "Osprey Fencing",
      standing: { state: "insurance_below", soon_days: 45 },
    },
  ],
  // The days of the default terms, the server's setting.
  default_terms_days: 30,
};

/** A staff member with `role`, each with an id of their own. */
function staff(role: Role, number = ROLES.indexOf(role) + 1): StaffUser {
  return {
    ...ADMIN,
    id: `01960000-0000-7000-8000-00000000000${number}`,
    email: `${role}${number}@alder.example.com`,
    role,
  };
}

function email(
  number: number,
  status: Email["status"],
  given: Partial<Email> = {},
): Email {
  return {
    id: `01960000-0000-7000-8000-0000000000e${number}`,
    received_date: "2025-03-10",
    from_address: "Greenway Lawn Care <greenway-billing@example.com>",
    subject: `Invoice GW-100${number}`,
    status,
    association: null,
    vendor: null,
    amount_cents: null,
    to_check: false,
    reason: null,
    possible_duplicates: [],
    ...given,
  };
}

function proposal(number: number, status: Proposal["status"]): Proposal {
  return {
    id: `01960000-0000-7000-8000-0000000000f${number}`,
    status,
    proposed_by: {
      agent_id: "01960000-0000-7000-8000-0000000000a9",
      name: "Invoice agent",
    },
    association: { id: A1, name: "Abbott Townhomes" },
    vendor: { id: vendor(1), name: "Greenway Lawn Care" },
    account: { code: "6100", name: "Landscaping" },
    fund: { code: "operating", name: "Operating fund" },
    invoice_number: `GW-100${number}`,
    invoice_date: "2025-03-10",
    amount_cents: 125000,
    description: "Mowing of the common areas",
  };
}

// A bill a person recorded by hand.
const BILL: Bill = {
  id: "01960000-0000-7000-8000-0000000000b1",
  association: { id: A1, name: "Abbott Townhomes" },
  vendor: { id: vendor(1), name: "Greenway Lawn Care" },
  account: { code: "6100", name: "Landscaping" },
  fund: { code: "operating", name: "Operating fund" },
  invoice_number: "GW-77",
  invoice_date: "2025-03-10",
  amount_cents: 125000,
  description: "Mowing of the common areas",
};
const AT = "2026-12-01T17:03:11.482913Z";

function handled(
  kind: Handling["kind"],
  given: Partial<Handling> = {},
): Handling {
  return {
    kind,
    reason: kind === "set_aside" ? "not_invoice" : null,
    note: null,
    by: "manager2@alder.example.com",
    at: AT,
    bill: kind === "recorded_by_hand" ? BILL : null,
    ...given,
  };
}

// The coding a proposal's status goes with.
const DECIDED: Record<string, Proposal["status"]> = {
  proposed: "pending",
  approved: "approved",
  rejected: "rejected",
};

/** An opened email: what its row holds but the possible duplicates, and
 * what the reading of one email adds. With nothing given, a new email has
 * no coding, one that needs a person has a reason, and one whose status
 * is a proposal's has that proposal. */
function detail(item: Email, given: Partial<Detail> = {}): Detail {
  const number = Number(item.id.slice(-1));
  const { possible_duplicates: _, ...row } = item;
  const proposalStatus = DECIDED[item.status];
  return {
    ...row,
    body: BODY,
    coding:
      item.status === "needs_person"
        ? {
            outcome: "needs_person",
            reason: "no association is named",
            model: "stand-in",
            coded_at: "2026-11-26T12:00:00.000000Z",
            proposal: null,
          }
        : proposalStatus === undefined
          ? null
          : {
              outcome: "proposed",
              reason: null,
              model: "stand-in",
              coded_at: "2026-11-26T12:00:00.000000Z",
              proposal: proposal(number, proposalStatus),
            },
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
    ...given,
  };
}

/** A coding that names a proposal of that status. */
function coded(number: number, status: Proposal["status"]): Detail["coding"] {
  return {
    outcome: "proposed",
    reason: null,
    model: "stand-in",
    coded_at: "2026-11-26T12:00:00.000000Z",
    proposal: proposal(number, status),
  };
}

function page(items: Email[]) {
  return { items, next_cursor: null };
}

function detailOf(item: { id: string }) {
  return `GET ${LIST_PATH}/${item.id}`;
}

/** Where the router is, as text, so that a test can read the address. */
function Address() {
  const location = useLocation();
  return (
    <p data-testid="address">
      {location.pathname}
      {location.search}
    </p>
  );
}

/** The page at both of its routes, with the address beside it, as a
 * signed-in person sees it. */
function renderPage(user: StaffUser | null, path: string) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <>
      <Routes>
        <Route path="/invoices" element={<InvoiceInbox />} />
        <Route path="/invoices/:emailId" element={<InvoiceInbox />} />
      </Routes>
      <Address />
    </>,
  );
}

/** The page with one email open, under "All", once its heading stands. */
async function open(
  user: StaffUser | null,
  item: { id: string; subject: string },
) {
  const view = renderPage(user, `/invoices/${item.id}?status=all`);
  await screen.findByRole("heading", { name: item.subject });
  return view;
}

const pane = () => document.querySelector(".inbox-detail") as HTMLElement;
const card = () => document.querySelector(".inbox-record") as HTMLElement;
const heading = () => pane().querySelector("h2");

// What the pane can offer for an email.
const OFFERS = [
  "Approve",
  "Reject",
  "Record the bill by hand",
  "Set aside",
  "Finish this email",
];

function offered(): string[] {
  return within(pane())
    .queryAllByRole("button")
    .map((button) => button.textContent ?? "")
    .filter((text) => OFFERS.includes(text));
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

/** Every POST made so far, by its path. */
function posts(calls: Request[]): string[] {
  return calls
    .filter((request) => request.method === "POST")
    .map((request) => new URL(request.url).pathname);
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

const RECORDED_RESULT = {
  handling_id: "01960000-0000-7000-8000-0000000000aa",
  bill_id: BILL.id,
};
const BILL_RESULT = {
  bill_id: BILL.id,
  entry_id: "01960000-0000-7000-8000-0000000000ee",
};

/** Opens the form that records the bill, and waits for its fields. */
async function openForm() {
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Record the bill by hand" }),
  );
  await within(card()).findByLabelText("Association");
}

const field = (label: string) =>
  within(card()).getByLabelText(label) as HTMLInputElement | HTMLSelectElement;

/** Fills the form's eight fields as a person types them from the email. */
async function fill(amount = "1,250.00") {
  await userEvent.selectOptions(field("Association"), "Abbott Townhomes");
  await userEvent.selectOptions(field("Vendor"), "Greenway Lawn Care");
  await userEvent.type(field("Invoice number"), "GW-77");
  fireEvent.change(field("Invoice date"), { target: { value: "2025-03-10" } });
  await userEvent.type(field("Amount"), amount);
  await userEvent.selectOptions(field("Fund"), "Operating fund");
  await userEvent.selectOptions(field("Account"), "6100 Landscaping");
  await userEvent.type(field("Description"), "Mowing of the common areas");
}

// The seven fields the ledger's command takes, as `fill` leaves the form.
const PAYLOAD = {
  association_id: A1,
  vendor_id: vendor(1),
  invoice_number: "GW-77",
  invoice_date: "2025-03-10",
  amount_cents: 125000,
  expense_account_id: account(1),
  description: "Mowing of the common areas",
};

/** What the form holds, field by field. */
function typed(): Record<string, string> {
  return Object.fromEntries(FIELDS.map((label) => [label, field(label).value]));
}

const FIELDS = [
  "Association",
  "Vendor",
  "Invoice number",
  "Invoice date",
  "Due",
  "Amount",
  "Fund",
  "Account",
  "Description",
];
const FILLED = {
  Association: A1,
  Vendor: vendor(1),
  "Invoice number": "GW-77",
  "Invoice date": "2025-03-10",
  // `fill` leaves it empty: a bill with no due day of its own.
  Due: "",
  Amount: "1,250.00",
  Fund: "operating",
  Account: account(1),
  Description: "Mowing of the common areas",
};

const pressRecord = () =>
  userEvent.click(within(card()).getByRole("button", { name: "Record bill" }));

/** Whether `WAITING_KEY` was invalidated since it was last set, and how
 * often the list had been asked each time it was. */
function watchWaiting(seen: () => string[]) {
  queryClient.setQueryData(WAITING_KEY, {
    work: 3,
    invoice_emails: 2,
    questionnaires: 1,
  });
  const listsWhenStale: number[] = [];
  const lists = () =>
    seen().filter((call) => call.startsWith(`GET ${LIST_PATH}?`)).length;
  const unsubscribe = queryClient.getQueryCache().subscribe((event) => {
    if (
      event.query.queryKey[0] === WAITING_KEY[0] &&
      event.type === "updated" &&
      event.action.type === "invalidate"
    ) {
      listsWhenStale.push(lists());
    }
  });
  return {
    stale: () => queryClient.getQueryState(WAITING_KEY)?.isInvalidated,
    listsWhenStale,
    lists,
    unsubscribe,
  };
}

const NEW = email(1, "new");
const HANDED = email(3, "needs_person", { reason: "no association is named" });
const PROPOSED = email(2, "proposed");

// protects=I2-24 and part 1 of the spec: an opened email offers what its status and the person's role allow, and an email with a bill that was recorded by hand and that it does not name yet always offers "Finish this email", so that no state is left with a bill and no button;
// fails_when=the two new buttons stand on an email that is not new and does not need a person, or for a read-only person, or are missing for one of the three roles; Approve or Reject is offered otherwise than today; a finished email offers anything; an email with an `unlinked_bill` and no handling lacks "Finish this email" in one of its five statuses, as once its proposal was rejected or approved, or offers the form, "Set aside" or Approve; it lacks Reject where it is to decide, or offers anything else in the four other statuses; an email a person finished whose proposal waits offers Approve or lacks Reject; or opening an email asks anything but its one reading;
// no_claim=requests are stubbed: the server decides, and its own tests hold that.
test("an opened email offers what its status and the person's role allow", async () => {
  const waiting = ["Record the bill by hand", "Set aside"];
  const finish = ["Finish this email"];
  // Each case: the email as its reading sends it, and what the three
  // roles are offered. A read-only person is offered nothing.
  const cases: [string, Detail, string[]][] = [
    // Rows 1, 2 and 5 of the spec's table.
    ["new", detail(NEW), waiting],
    ["needs a person", detail(HANDED), waiting],
    ["to decide", detail(PROPOSED), ["Approve", "Reject"]],
    ["approved", detail(email(4, "approved")), []],
    ["rejected", detail(email(5, "rejected")), ["Record the bill by hand"]],
    [
      "recorded by hand",
      detail(email(6, "recorded_by_hand"), {
        handling: handled("recorded_by_hand"),
      }),
      [],
    ],
    [
      "set aside",
      detail(email(7, "set_aside"), { handling: handled("set_aside") }),
      [],
    ],
    // Row 3: a bill recorded by hand that the email does not name yet, in
    // each of the five statuses it can then have.
    ["new, unnamed bill", detail(NEW, { unlinked_bill: BILL }), finish],
    [
      "needs a person, unnamed bill",
      detail(HANDED, { unlinked_bill: BILL }),
      finish,
    ],
    [
      "to decide, unnamed bill",
      detail(PROPOSED, { unlinked_bill: BILL }),
      ["Reject", "Finish this email"],
    ],
    [
      "approved, unnamed bill",
      detail(email(4, "approved"), { unlinked_bill: BILL }),
      finish,
    ],
    [
      "rejected, unnamed bill",
      detail(email(5, "rejected"), { unlinked_bill: BILL }),
      finish,
    ],
    // Row 4: a person finished the email, and the agent's proposal waits.
    [
      "recorded by hand, proposal waits",
      detail(email(6, "recorded_by_hand"), {
        handling: handled("recorded_by_hand"),
        coding: coded(6, "pending"),
      }),
      ["Reject"],
    ],
    [
      "set aside, proposal waits",
      detail(email(7, "set_aside"), {
        handling: handled("set_aside"),
        coding: coded(7, "pending"),
      }),
      ["Reject"],
    ],
    // Row 5: finished, with a proposal that was decided, and one set aside
    // while a bill was recorded.
    [
      "recorded by hand, proposal rejected",
      detail(email(6, "recorded_by_hand"), {
        handling: handled("recorded_by_hand"),
        coding: coded(6, "rejected"),
      }),
      [],
    ],
    [
      "set aside, with a bill under its key",
      detail(email(7, "set_aside"), {
        handling: handled("set_aside"),
        unlinked_bill: BILL,
      }),
      [],
    ],
  ];
  for (const role of ROLES) {
    for (const [name, shown, offers] of cases) {
      const item = email(Number(shown.id.slice(-1)), shown.status);
      const { seen } = stubFetch({
        [LIST]: () => json(200, page([item])),
        [detailOf(shown)]: () => json(200, shown),
      });
      const view = await open(staff(role), shown);
      await within(pane()).findByText("Coding");
      expect(offered(), `${role}: ${name}`).toEqual(
        role === "read_only" ? [] : offers,
      );
      // Nothing is said until a person acts, and no form stands open.
      expect(screen.queryByRole("alert"), `${role}: ${name}`).toBeNull();
      expect(card(), `${role}: ${name}`).toBeNull();
      expect(screen.queryByLabelText("Reason")).toBeNull();
      // Opening an email asks its one reading, beside the list's, and
      // nothing else: the form's choices are not asked.
      expect(seen(), `${role}: ${name}`).toEqual([
        detailOf(shown),
        `${LIST}?limit=50`,
      ]);
      view.unmount();
      queryClient.clear();
    }
  }
});

// protects=I2-25, look rule 14 and rule 7 of the piece: the form that records a bill by hand stands beside the email's own text, in the place of the list, and starts empty: a person types each field from the email, and no code fills one;
// fails_when=the form does not take the list's place, or the email's body is not drawn beside it character for character; the address changes; the form's choices are asked before the form opens; the nine fields stand in another order, the keyboard's place is not in the first, or a field holds a choice or a text when the form opens, for a new email or for one that needs a person, also where the body holds every labelled line; Fund holds funds of another association, or Account accounts of another fund; Cancel sends anything, does not bring the list back or leaves the keyboard's place elsewhere than on "Record the bill by hand";
// no_claim=requests are stubbed; how the two cards stand side by side is the style sheet's, and judged from the photographs.
test("the form opens in the place of the list, beside the email, with every field empty", async () => {
  for (const item of [NEW, HANDED]) {
    const { seen, calls } = stubFetch({
      [LIST]: () => json(200, page([item])),
      [detailOf(item)]: () => json(200, detail(item)),
      [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    });
    const view = await open(staff("manager"), item);
    const address = screen.getByTestId("address").textContent;
    expect(address).toBe(`/invoices/${item.id}?status=all`);
    // Before the form opens: the list and the pane, and no choices asked.
    expect(
      Array.from(document.querySelector(".inbox")?.children ?? []).map(
        (child) => child.className,
      ),
    ).toEqual(["inbox-list", "inbox-detail"]);
    expect(seen()).toEqual([detailOf(item), `${LIST}?limit=50`]);

    await openForm();

    // The pane, and after it the form in a second card: no list.
    expect(
      Array.from(document.querySelector(".inbox")?.children ?? []).map(
        (child) => child.className,
      ),
    ).toEqual(["inbox-detail", "inbox-record"]);
    expect(document.querySelector(".inbox-list")).toBeNull();
    expect(pane().querySelector("pre.email-body")?.textContent).toBe(BODY);
    expect(screen.getByTestId("address").textContent).toBe(address);
    // The choices are asked when the form opens, with the reader's day.
    expect(seen()).toEqual([detailOf(item), `${LIST}?limit=50`, ASKED_OPTIONS]);
    // The heading, and the nine fields in order: "Due" stands after
    // "Invoice date" (docs/specs/w1-when-it-is-due.md).
    expect(card().querySelector("h2")?.textContent).toBe(
      "Record the bill by hand",
    );
    expect(
      Array.from(card().querySelectorAll("label")).map(
        (label) => label.firstChild?.textContent,
      ),
    ).toEqual(FIELDS);
    // The keyboard's place is in the first field.
    expect(document.activeElement).toBe(field("Association"));
    // Every field is empty: no choice is made, and no text stands in a
    // field, though the body holds every labelled line.
    expect(typed(), item.status).toEqual(
      Object.fromEntries(FIELDS.map((label) => [label, ""])),
    );
    for (const label of ["Association", "Vendor", "Fund", "Account"]) {
      expect(
        (field(label) as HTMLSelectElement).selectedOptions[0]?.textContent,
        label,
      ).toBe("");
    }
    // The two buttons of the pane gave way to the form's own.
    expect(offered()).toEqual([]);
    expect(
      within(card())
        .getAllByRole("button")
        .map((button) => button.textContent),
    ).toEqual(["Record bill", "Cancel"]);

    // Fund holds the chosen association's funds, and Account that fund's
    // accounts alone, each as its code and its name.
    const optionsOf = (label: string) =>
      Array.from((field(label) as HTMLSelectElement).options).map(
        (option) => option.textContent,
      );
    expect(optionsOf("Association")).toEqual([
      "",
      "Abbott Townhomes",
      "Birch Court",
    ]);
    expect(optionsOf("Fund")).toEqual([""]);
    expect(optionsOf("Account")).toEqual([""]);
    await userEvent.selectOptions(field("Association"), "Abbott Townhomes");
    expect(optionsOf("Fund")).toEqual(["", "Operating fund", "Reserve fund"]);
    expect(optionsOf("Account")).toEqual([""]);
    await userEvent.selectOptions(field("Fund"), "Reserve fund");
    expect(optionsOf("Account")).toEqual(["", "7100 Roofing"]);
    await userEvent.selectOptions(field("Fund"), "Operating fund");
    expect(optionsOf("Account")).toEqual([
      "",
      "6100 Landscaping",
      "6200 Plumbing",
    ]);
    await userEvent.selectOptions(field("Account"), "6200 Plumbing");
    // Another association: its own fund, and no account chosen.
    await userEvent.selectOptions(field("Association"), "Birch Court");
    expect(optionsOf("Fund")).toEqual(["", "Operating fund"]);
    expect(field("Fund").value).toBe("");
    expect(field("Account").value).toBe("");
    expect(optionsOf("Account")).toEqual([""]);
    // The text fields take as much as the command does.
    expect(field("Invoice number").getAttribute("maxlength")).toBe("100");
    expect(field("Description").getAttribute("maxlength")).toBe("200");
    expect(field("Invoice date").getAttribute("type")).toBe("date");

    // Cancel sends nothing, brings the list back, and puts the keyboard's
    // place on the button that opened the form.
    await userEvent.click(
      within(card()).getByRole("button", { name: "Cancel" }),
    );
    expect(card()).toBeNull();
    expect(document.querySelector(".inbox-list")).not.toBeNull();
    expect(offered()).toEqual(["Record the bill by hand", "Set aside"]);
    expect(document.activeElement).toBe(
      within(pane()).getByRole("button", { name: "Record the bill by hand" }),
    );
    expect(posts(calls)).toEqual([]);
    expect(screen.getByTestId("address").textContent).toBe(address);
    // The form opens empty again: what was typed is gone.
    await openForm();
    expect(typed()).toEqual(
      Object.fromEntries(FIELDS.map((label) => [label, ""])),
    );
    view.unmount();
    queryClient.clear();
  }
});

// protects=I2-25, Bills page rule 1 and the spec's rule 1: "Record bill" sends the ledger's own command, as it is, under the key the email's reading gave, and then the command that names the bill, one at a time, and nothing else;
// fails_when=the first command goes out under a key the page made, or with another field than the form's seven, or with the amount as dollars; the second is sent before the first is answered, carries anything but the email's id, or is not sent after an answer that was a replay; anything else is sent; the email and the list are not asked again; the form stays, the list does not come back, or the keyboard's place is not on the email's heading; or a second press while a request is on its way sends something;
// no_claim=requests are stubbed: over HTTP a replay is answered as a call that was carried out, with the stored result, so the page cannot tell the two apart and treats them alike.
test("Record bill sends the ledger's command under the email's key, then the one that names the bill", async () => {
  let recorded = false;
  const shown = (): Detail =>
    recorded
      ? detail(email(1, "recorded_by_hand"), {
          handling: handled("recorded_by_hand"),
        })
      : detail(NEW);
  let answer: (response: Response) => void = () => {};
  const first = new Promise<Response>((resolve) => {
    answer = resolve;
  });
  const { seen, calls } = stubFetch({
    [LIST]: () =>
      json(200, page([recorded ? email(1, "recorded_by_hand") : NEW])),
    [detailOf(NEW)]: () => json(200, shown()),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    [RECORD]: () => first,
    [RECORDED]: () => {
      recorded = true;
      return executed(RECORDED_RESULT);
    },
  });
  const user = staff("accountant");
  await open(user, NEW);
  await openForm();
  await fill();
  expect(typed()).toEqual(FILLED);
  const before = seen().length;

  await pressRecord();

  // The first is on its way: both buttons are disabled, a second press
  // sends nothing, and the second command waits for the first's answer.
  await waitFor(() => expect(posts(calls)).toEqual([RECORD_PATH]));
  for (const name of ["Record bill", "Cancel"]) {
    expect(within(card()).getByRole("button", { name })).toHaveProperty(
      "disabled",
      true,
    );
  }
  await pressRecord();
  fireEvent.submit(card().querySelector("form") as HTMLFormElement);
  expect(posts(calls)).toEqual([RECORD_PATH]);

  // Answered, as a call that was carried out and as a replay alike.
  answer(executed(BILL_RESULT));
  await within(pane()).findByText("What a person did");

  // The ledger's command: exactly the seven fields, under the email's key.
  expect(await sentTo(calls, RECORD_PATH)).toEqual([
    { idempotency_key: `invoice-inbox:bill:${NEW.id}`, payload: PAYLOAD },
  ]);
  // Then the command that names the bill, with the email's id alone,
  // under a key of the page's own.
  const marks = await sentTo(calls, RECORDED_PATH);
  expect(marks.map((mark) => mark.payload)).toEqual([{ email_id: NEW.id }]);
  expect(marks[0]?.idempotency_key).toMatch(/^[0-9a-f-]{36}$/);
  // Then the email and the list are asked again, and nothing else.
  expect(seen().slice(before)).toEqual([
    RECORD,
    RECORDED,
    detailOf(NEW),
    `${LIST}?limit=50`,
  ]);
  // The form is gone, the list is back, and the keyboard's place is on
  // the email's heading, which is no stop of the Tab key.
  expect(card()).toBeNull();
  expect(document.querySelector(".inbox-list")).not.toBeNull();
  await waitFor(() => expect(document.activeElement).toBe(heading()));
  expect(heading()?.getAttribute("tabindex")).toBe("-1");
  expect(offered()).toEqual([]);
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=I2-25 and I2-33: the amount a person types goes out as whole cents, and a text that is no amount goes nowhere;
// fails_when=one of "1250", "1,250.00" and "$1,250.00" is not sent as 125000, as when it is sent as dollars or read as a number with a fraction; or "12.5" is sent, or is refused with other words than the page's;
// no_claim=requests are stubbed; every other form of an amount is held by web/src/amounts.test.ts.
test("the amount is sent as whole cents, and a text that is no amount is not sent", async () => {
  for (const amount of ["1250", "1,250.00", "$1,250.00"]) {
    const { calls } = stubFetch({
      [LIST]: () => json(200, page([NEW])),
      [detailOf(NEW)]: () => json(200, detail(NEW)),
      [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
      [RECORD]: () => executed(BILL_RESULT),
      [RECORDED]: () => executed(RECORDED_RESULT),
    });
    const view = await open(staff("manager"), NEW);
    await openForm();
    await fill(amount);
    await pressRecord();
    await waitFor(() =>
      expect(posts(calls)).toEqual([RECORD_PATH, RECORDED_PATH]),
    );
    const [sent] = await sentTo(calls, RECORD_PATH);
    expect(sent?.payload.amount_cents, amount).toBe(125000);
    expect(sent?.payload, amount).toEqual(PAYLOAD);
    await waitFor(() => expect(card()).toBeNull());
    view.unmount();
    queryClient.clear();
  }

  const { calls } = stubFetch({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () => json(200, detail(NEW)),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
  });
  await open(staff("manager"), NEW);
  await openForm();
  await fill("12.5");
  await pressRecord();
  const alert = await within(card()).findByRole("alert");
  expect(alert.textContent).toBe(
    "Write the amount as dollars and cents, as in 1,250.00.",
  );
  expect(posts(calls)).toEqual([]);
  // The form stays as it was filled.
  expect(typed()).toEqual({ ...FILLED, Amount: "12.5" });
});

// The status and the code of every refusal of the ledger's command the
// form has words of its own for: the codes of I2-4, written out here and
// in server/agents/tests/test_inbox_by_hand.py.
const FORM_REFUSALS: Record<string, number> = {
  duplicate: 409,
  no_period: 409,
  period_closed: 409,
  vendor_inactive: 409,
  wrong_association: 409,
  not_expense_account: 409,
  key_reuse_mismatch: 409,
  not_found: 404,
  validation_error: 422,
  forbidden: 403,
};

// protects=I2-26: whatever the ledger's command refuses, the form says so in words and stays as the person filled it, and the email is not marked;
// fails_when=a refusal of the table reads otherwise, as `not_expense_account` shown as "Could not save. Try again."; it is not shown in an alert in the form; `mark_email_recorded` is sent after a refusal; the form closes or loses what was typed; or the codes the table has words for are not the codes of I2-4;
// no_claim=requests are stubbed: that the ledger's command answers each of these codes is held by the server's test of the same list.
test("every refusal of the ledger's command is said in words, and the form stays as it was filled", {
  // Thirteen refusals, and for each the whole inbox drawn and some forty
  // characters typed: more than a test's five seconds on a busy machine.
  timeout: 60_000,
}, async () => {
  const table: [number, string, string][] = [
    [409, "duplicate", "This vendor already has an invoice with that number."],
    [409, "no_period", "The books have no month for that date."],
    [409, "period_closed", "That month is closed."],
    [409, "vendor_inactive", "That vendor is inactive."],
    [409, "wrong_association", "That account is not this association's."],
    [409, "not_expense_account", "That account is not an expense account."],
    [
      404,
      "not_found",
      "The association, the vendor or the account was not found.",
    ],
    [
      422,
      "validation_error",
      "The bill is not valid. Check the number, the day, the amount and the description.",
    ],
    [403, "forbidden", NOT_ALLOWED],
    // 500, and any other answer.
    [500, "internal_error", NOT_SAVED],
    [409, "some_other_code", NOT_SAVED],
    [404, "duplicate", NOT_SAVED],
    [422, "period_closed", NOT_SAVED],
  ];
  // The codes with words of their own, and the one that is held apart
  // below, are the codes of I2-4.
  const worded = Object.fromEntries(
    table
      .filter(([, , text]) => text !== NOT_SAVED)
      .map(([status, code]) => [code, status]),
  );
  expect({ ...worded, key_reuse_mismatch: 409 }).toEqual(FORM_REFUSALS);

  for (const [status, code, text] of table) {
    const { calls, seen } = stubFetch({
      [LIST]: () => json(200, page([HANDED])),
      [detailOf(HANDED)]: () => json(200, detail(HANDED)),
      [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
      [RECORD]: () => refusal(status, code),
    });
    const view = await open(staff("manager"), HANDED);
    const waiting = watchWaiting(seen);
    await openForm();
    await fill();
    const before = seen().length;
    await pressRecord();
    const alert = await within(card()).findByRole("alert");
    expect(alert.textContent, `${status} ${code}`).toBe(text);
    // The email is not marked, nothing is asked again, and nothing that
    // waits has changed.
    await waitFor(() =>
      expect(
        within(card()).getByRole("button", { name: "Record bill" }),
      ).toHaveProperty("disabled", false),
    );
    expect(posts(calls), code).toEqual([RECORD_PATH]);
    expect(seen().slice(before), code).toEqual([RECORD]);
    expect(waiting.stale(), code).toBe(false);
    // The form stays open with what was typed.
    expect(typed(), code).toEqual(FILLED);
    expect(document.querySelector(".inbox-list"), code).toBeNull();
    expect(within(pane()).queryByRole("alert"), code).toBeNull();
    waiting.unsubscribe();
    view.unmount();
    queryClient.clear();
  }
});

// protects=I2-26, I2-42 and Bills page rule 5: after no answer, and after a refusal that says the email's key holds another call, the email is asked again and nothing more is sent until it has been, and the page shows what the email then offers;
// fails_when=after `key_reuse_mismatch` or no answer the page sends anything before the email was asked again, or sends `mark_email_recorded`; the words are not the table's; the form stays open, with its button to press, where the email then holds what a person did or a bill under its key; "Finish this email" does not stand where the email holds such a bill and no handling; the form closes, or loses what was typed, where the email holds neither; or `WAITING_KEY` is not invalidated once, after the email and the list were asked again;
// no_claim=requests are stubbed. What the key holds is not known to the page, and the sentence does not say.
test("after no answer and after a key that holds another call, the email is asked again", async () => {
  const outcomes: [string, () => Response, string][] = [
    ["key_reuse_mismatch", () => refusal(409, "key_reuse_mismatch"), KEY_HELD],
    ["no answer", noAnswer, UNKNOWN],
  ];
  // What the email holds when it is asked again.
  const then: [string, Detail][] = [
    [
      "what a person did",
      detail(email(3, "recorded_by_hand"), {
        handling: handled("recorded_by_hand"),
        coding: detail(HANDED).coding,
      }),
    ],
    ["a bill under its key", detail(HANDED, { unlinked_bill: BILL })],
    ["neither", detail(HANDED)],
  ];
  for (const [name, respond, text] of outcomes) {
    for (const [holds, after] of then) {
      const where = `${name}, then ${holds}`;
      let sent = false;
      const { calls, seen } = stubFetch({
        [LIST]: () => json(200, page([HANDED])),
        [detailOf(HANDED)]: () => json(200, sent ? after : detail(HANDED)),
        [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
        [RECORD]: () => {
          sent = true;
          return respond();
        },
      });
      const view = await open(staff("manager"), HANDED);
      const waiting = watchWaiting(seen);
      await openForm();
      await fill();
      const before = seen().length;
      await pressRecord();
      const alert = await screen.findByRole("alert");
      expect(alert.textContent, where).toBe(text);
      // The email and the list were asked again, and nothing was sent
      // after the first command: the email is not marked.
      expect(seen().slice(before), where).toEqual([
        RECORD,
        detailOf(HANDED),
        `${LIST}?limit=50`,
      ]);
      expect(posts(calls), where).toEqual([RECORD_PATH]);
      // What waits may have changed: said once, after the list was asked.
      await waitFor(() => expect(waiting.stale(), where).toBe(true));
      expect(waiting.listsWhenStale, where).toEqual([waiting.lists()]);
      if (holds === "neither") {
        // The form stays open with what was typed, and says so itself.
        expect(card().contains(alert), where).toBe(true);
        expect(typed(), where).toEqual(FILLED);
        expect(
          within(card()).getByRole("button", { name: "Record bill" }),
        ).toHaveProperty("disabled", false);
      } else {
        // The form is gone, and the pane says so and shows what the
        // email then offers.
        expect(card(), where).toBeNull();
        expect(pane().contains(alert), where).toBe(true);
        expect(document.querySelector(".inbox-list"), where).not.toBeNull();
        if (holds === "what a person did") {
          expect(within(pane()).getByText("What a person did")).toBeTruthy();
          expect(offered(), where).toEqual([]);
          await waitFor(() =>
            expect(document.activeElement, where).toBe(heading()),
          );
        } else {
          expect(offered(), where).toEqual(["Finish this email"]);
          await waitFor(() =>
            expect(document.activeElement, where).toBe(
              within(pane()).getByRole("button", { name: "Finish this email" }),
            ),
          );
        }
      }
      waiting.unsubscribe();
      view.unmount();
      queryClient.clear();
    }
  }
});

// protects=I2-26, I2-42 and the spec's part 2: when the bill is recorded and the second request fails, the bill stands, the page says so, and one press finishes the email, with no second bill;
// fails_when=the second request was refused or brought no answer and the page does not say "The bill was recorded. The email does not name it yet.", the form stays open, "Finish this email" does not stand with the keyboard's place on it, or the bill is not shown; "Finish this email" sends the ledger's command again, or anything but `mark_email_recorded` with the email's id; `WAITING_KEY` is not invalidated once after the run, and once more after the email was finished; or the email does not then read as recorded by hand, with the keyboard's place on its heading;
// no_claim=requests are stubbed: the email's reading then holds the bill as `unlinked_bill`, as the server sends it for a bill a staff member recorded under the email's key.
test("when the second request fails the bill stands, and Finish this email sends the second alone", async () => {
  const failures: [string, () => Response][] = [
    ["refused", () => refusal(409, "no_bill")],
    ["refused for the role", () => refusal(403, "forbidden")],
    ["no answer", noAnswer],
  ];
  for (const [name, respond] of failures) {
    let billed = false;
    let named = false;
    let marks = 0;
    const shown = (): Detail =>
      named
        ? detail(email(1, "recorded_by_hand"), {
            handling: handled("recorded_by_hand"),
          })
        : detail(NEW, { unlinked_bill: billed ? BILL : null });
    const { calls, seen } = stubFetch({
      [LIST]: () =>
        json(200, page([named ? email(1, "recorded_by_hand") : NEW])),
      [detailOf(NEW)]: () => json(200, shown()),
      [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
      [RECORD]: () => {
        billed = true;
        return executed(BILL_RESULT);
      },
      [RECORDED]: () => {
        marks += 1;
        if (marks === 1) {
          return respond();
        }
        named = true;
        return executed(RECORDED_RESULT);
      },
    });
    const view = await open(staff("manager"), NEW);
    const waiting = watchWaiting(seen);
    await openForm();
    await fill();
    await pressRecord();

    const alert = await within(pane()).findByRole("alert");
    expect(alert.textContent, name).toBe(NOT_NAMED);
    // The form is gone and the list is back; the pane shows the bill and
    // the one button, with the keyboard's place on it.
    expect(card(), name).toBeNull();
    expect(document.querySelector(".inbox-list"), name).not.toBeNull();
    expect(offered(), name).toEqual(["Finish this email"]);
    const finish = within(pane()).getByRole("button", {
      name: "Finish this email",
    });
    await waitFor(() => expect(document.activeElement, name).toBe(finish));
    const step = pane().querySelector(".next-step") as HTMLElement;
    expect(step.querySelector("p")?.textContent, name).toBe(
      "A bill was recorded from this email by hand, and the email does not name it yet.",
    );
    expect(step.querySelector("dl.recorded-bill"), name).not.toBeNull();
    expect(posts(calls), name).toEqual([RECORD_PATH, RECORDED_PATH]);
    // The bill is one more that waits: said once, after the list was
    // asked again.
    await waitFor(() => expect(waiting.stale(), name).toBe(true));
    expect(waiting.listsWhenStale, name).toEqual([waiting.lists()]);
    waiting.unsubscribe();

    // One press: the second command alone, and never the ledger's.
    const again = watchWaiting(seen);
    const before = seen().length;
    await userEvent.click(finish);
    await within(pane()).findByText("What a person did");
    expect(posts(calls), name).toEqual([
      RECORD_PATH,
      RECORDED_PATH,
      RECORDED_PATH,
    ]);
    const sent = await sentTo(calls, RECORDED_PATH);
    expect(sent.map((mark) => mark.payload)).toEqual([
      { email_id: NEW.id },
      { email_id: NEW.id },
    ]);
    // The same call under the same key: a replay, had the first been
    // carried out after all.
    expect(sent[1]?.idempotency_key).toBe(sent[0]?.idempotency_key);
    expect(seen().slice(before), name).toEqual([
      RECORDED,
      detailOf(NEW),
      `${LIST}?limit=50`,
    ]);
    await waitFor(() => expect(again.stale(), name).toBe(true));
    expect(again.listsWhenStale, name).toEqual([again.lists()]);
    again.unsubscribe();
    expect(offered(), name).toEqual([]);
    expect(within(pane()).queryByRole("alert"), name).toBeNull();
    await waitFor(() => expect(document.activeElement, name).toBe(heading()));
    view.unmount();
    queryClient.clear();
  }
});

const REASONS: [string, string][] = [
  ["Not an invoice", "not_invoice"],
  ["A duplicate", "duplicate"],
  ["Sent to the wrong company", "wrong_company"],
  ["Other", "other"],
];

// protects=I2-27 and look rule 14: a person sets an email aside with one of four reasons, and a few words for "Other" alone;
// fails_when=the form does not hold the four reasons in order, or the keyboard's place is not on Reason when it opens; "Other" does not ask for its few words, or sends them untrimmed; another reason sends a note that is not null; the command is sent twice, with another email's id, or before the button is pressed; the email is not asked again, or the keyboard's place is not on its heading once it is set aside; Cancel sends anything or leaves the keyboard's place elsewhere than on "Set aside";
// no_claim=requests are stubbed.
test("Set aside asks for one of four reasons, and sends a note for Other alone", async () => {
  for (const [words, reason] of REASONS) {
    let aside = false;
    const done = (): Detail =>
      detail(email(3, "set_aside"), {
        coding: detail(HANDED).coding,
        handling: handled("set_aside", {
          reason: reason as Handling["reason"],
          note: reason === "other" ? "A newsletter" : null,
        }),
      });
    const { calls, seen } = stubFetch({
      [LIST]: () => json(200, page([aside ? email(3, "set_aside") : HANDED])),
      [detailOf(HANDED)]: () => json(200, aside ? done() : detail(HANDED)),
      [SET_ASIDE]: () => {
        aside = true;
        return executed({ handling_id: RECORDED_RESULT.handling_id });
      },
    });
    const view = await open(staff("accountant"), HANDED);
    const opener = within(pane()).getByRole("button", { name: "Set aside" });
    await userEvent.click(opener);

    // The small form, in the place of the two buttons, with the
    // keyboard's place on Reason.
    const select = within(pane()).getByLabelText("Reason") as HTMLSelectElement;
    expect(document.activeElement).toBe(select);
    expect(
      Array.from(select.options).map((option) => [option.text, option.value]),
    ).toEqual(REASONS);
    expect(offered()).toEqual([]);
    expect(
      within(pane().querySelector(".next-step") as HTMLElement)
        .getAllByRole("button")
        .map((button) => button.textContent),
    ).toEqual(["Set this email aside", "Cancel"]);
    expect(within(pane()).queryByLabelText("In a few words")).toBeNull();
    // Cancel sends nothing, and the keyboard's place is on "Set aside".
    await userEvent.click(
      within(pane()).getByRole("button", { name: "Cancel" }),
    );
    expect(posts(calls)).toEqual([]);
    expect(offered()).toEqual(["Record the bill by hand", "Set aside"]);
    await waitFor(() =>
      expect(document.activeElement).toBe(
        within(pane()).getByRole("button", { name: "Set aside" }),
      ),
    );

    await userEvent.click(
      within(pane()).getByRole("button", { name: "Set aside" }),
    );
    await userEvent.selectOptions(
      within(pane()).getByLabelText("Reason"),
      words,
    );
    if (reason === "other") {
      // Its few words are required: with none, nothing is sent.
      const few = within(pane()).getByLabelText("In a few words");
      expect(few.getAttribute("maxlength")).toBe("200");
      expect(few).toHaveProperty("required", true);
      await userEvent.type(few, "   ");
      fireEvent.submit(pane().querySelector("form") as HTMLFormElement);
      expect(posts(calls)).toEqual([]);
      await userEvent.clear(few);
      await userEvent.type(few, "  A newsletter  ");
    } else {
      expect(within(pane()).queryByLabelText("In a few words")).toBeNull();
    }
    const before = seen().length;
    await userEvent.click(
      within(pane()).getByRole("button", { name: "Set this email aside" }),
    );
    await within(pane()).findByText("What a person did");

    // Once, with the email's id, the reason and its note.
    const sent = await sentTo(calls, SET_ASIDE_PATH);
    expect(
      sent.map((call) => call.payload),
      words,
    ).toEqual([
      {
        email_id: HANDED.id,
        reason,
        note: reason === "other" ? "A newsletter" : null,
      },
    ]);
    expect(seen().slice(before), words).toEqual([
      SET_ASIDE,
      detailOf(HANDED),
      `${LIST}?limit=50`,
    ]);
    expect(posts(calls)).toEqual([SET_ASIDE_PATH]);
    // The email is finished: nothing is offered, and the keyboard's place
    // is on its heading.
    expect(offered()).toEqual([]);
    await waitFor(() => expect(document.activeElement).toBe(heading()));
    expect(
      within(pane()).getByText(
        reason === "other" ? "Reason: Other: A newsletter" : `Reason: ${words}`,
      ),
    ).toBeTruthy();
    view.unmount();
    queryClient.clear();
  }
});

// protects=I2-27: each refusal of a setting aside is said in words, and the email is shown as it then is;
// fails_when=`not_waiting`, `already_finished`, `bill_recorded` or a 403 reads otherwise than the spec says, another refusal says anything but "Could not save. Try again.", the refusal is not in an alert, or the email is not asked again after it;
// no_claim=requests are stubbed.
test("each refusal of a setting aside is said in words, and the email is asked again", async () => {
  const table: [number, string, string][] = [
    [409, "not_waiting", "This email no longer waits for a person."],
    [409, "already_finished", "This email is already finished."],
    [409, "bill_recorded", "A bill was recorded from this email. Finish it."],
    [403, "forbidden", NOT_ALLOWED],
    [500, "internal_error", NOT_SAVED],
    [409, "duplicate", NOT_SAVED],
    [422, "validation_error", NOT_SAVED],
  ];
  for (const [status, code, text] of table) {
    const { calls, seen } = stubFetch({
      [LIST]: () => json(200, page([NEW])),
      [detailOf(NEW)]: () => json(200, detail(NEW)),
      [SET_ASIDE]: () => refusal(status, code),
    });
    const view = await open(staff("admin"), NEW);
    const waiting = watchWaiting(seen);
    await userEvent.click(
      within(pane()).getByRole("button", { name: "Set aside" }),
    );
    const before = seen().length;
    await userEvent.click(
      within(pane()).getByRole("button", { name: "Set this email aside" }),
    );
    const alert = await within(pane()).findByRole("alert");
    expect(alert.textContent, `${status} ${code}`).toBe(text);
    await waitFor(() =>
      expect(seen().slice(before), code).toEqual([
        SET_ASIDE,
        detailOf(NEW),
        `${LIST}?limit=50`,
      ]),
    );
    expect(posts(calls), code).toEqual([SET_ASIDE_PATH]);
    // A refusal changed nothing that waits.
    expect(waiting.stale(), code).toBe(false);
    waiting.unsubscribe();
    view.unmount();
    queryClient.clear();
  }
});

/** The row of the list that holds the email of that id, by the one link
 * of its row that is the subject's. A mark of another row can hold a link
 * to the same address. */
function rowOf(item: { id: string }): HTMLTableRowElement {
  const link = Array.from(
    document.querySelectorAll("table.emails a.row-link"),
  ).find((found) =>
    (found.getAttribute("href") ?? "").startsWith(`/invoices/${item.id}`),
  );
  const row = link?.closest("tr");
  if (!row) {
    throw new Error(`no row for ${item.id}`);
  }
  return row;
}

function other(item: Email, given: Partial<Other> = {}): Other {
  return {
    id: item.id,
    received_date: item.received_date,
    subject: item.subject,
    status: item.status,
    ...given,
  };
}

// protects=I2-28, look rules 5 and 15 and rule 7 of the piece: a row of the inbox says which other email has its sender and its invoice number, in words that say what matched and never that the two are one invoice;
// fails_when=a row whose email has a possible duplicate does not hold, after its subject's link and its reason, one mark whose whole text is the two words and the sentence with the other's subject, its day in words and its state's words; the two words are not in a `strong` element; the other's subject is no link to its address with the list's filter kept, or an email with no subject is not linked as "(no subject)"; a row with none holds a mark, or one with two holds one; the page says "likely", or "same invoice" where " number" does not follow; the mark's link is a `row-link`, or stands before the subject's; the mark is a pill; or the mark of a finished email is not quiet;
// no_claim=requests are stubbed: which emails are a pair is the server's rule, held by its own tests.
test("a row of the list names its email's possible duplicates, in words that say what matched", async () => {
  const first = email(1, "proposed", { subject: "Invoice DEMO-0001" });
  const second = email(2, "needs_person", {
    subject: "Invoice DEMO-0001",
    received_date: "2025-03-11",
    reason: "no association is named",
  });
  const bare = email(3, "new", { subject: "" });
  const alone = email(4, "new");
  const finished = email(5, "approved");
  const set = email(6, "set_aside");
  const rows: Email[] = [
    { ...first, possible_duplicates: [other(second), other(bare)] },
    { ...second, possible_duplicates: [other(first)] },
    { ...bare, possible_duplicates: [other(first)] },
    alone,
    { ...finished, possible_duplicates: [other(set)] },
    { ...set, possible_duplicates: [other(finished)] },
  ];
  stubFetch({ [LIST]: () => json(200, page(rows)) });
  // Under a choice of Status, which every link of the list keeps.
  renderPage(staff("read_only"), "/invoices?status=all");
  await screen.findByRole("link", { name: "Invoice GW-1004" });

  const marksOf = (item: Email) =>
    Array.from(rowOf(item).querySelectorAll("p.row-duplicate"));
  // One mark, whose whole text is the two words and the sentence.
  const [mark] = marksOf(second);
  expect(marksOf(second)).toHaveLength(1);
  expect(mark?.textContent).toBe(
    "Possible duplicate. Same sender and same invoice number as Invoice DEMO-0001, received Mar 10, 2025, To decide.",
  );
  // The two words stand in a `strong` element, and no other.
  expect(
    Array.from(mark?.querySelectorAll("strong") ?? []).map(
      (strong) => strong.textContent,
    ),
  ).toEqual(["Possible duplicate."]);
  // The other's subject is a link to that email's address, with the
  // list's filter kept.
  const links = Array.from(mark?.querySelectorAll("a") ?? []);
  expect(
    links.map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["Invoice DEMO-0001", `/invoices/${first.id}?status=all`]]);
  expect(links[0]?.className).toBe("");
  // It stands in the subject's cell, after the subject's link and after
  // the reason, each a block of its own.
  const cell = rowOf(second).children[2] as HTMLElement;
  expect(Array.from(cell.children).map((child) => child.className)).toEqual([
    "row-link",
    "row-reason",
    "row-duplicate",
  ]);
  // The subject's link is the first link of its cell, and the one link of
  // the class `row-link` in its row.
  for (const item of rows) {
    const row = rowOf(item);
    const subject = row.children[2]?.querySelector("a");
    expect(subject?.className, item.id).toBe("row-link");
    expect(subject?.getAttribute("href"), item.id).toBe(
      `/invoices/${item.id}?status=all`,
    );
    expect(row.querySelectorAll("a.row-link"), item.id).toHaveLength(1);
    // The other cells hold no mark.
    expect(row.querySelectorAll(".row-duplicate").length, item.id).toBe(
      row.children[2]?.querySelectorAll(".row-duplicate").length,
    );
  }
  // Two possible duplicates: two marks, in the order sent. An email with
  // no subject is linked as "(no subject)", and its state is its own.
  expect(marksOf(first).map((found) => found.textContent)).toEqual([
    "Possible duplicate. Same sender and same invoice number as Invoice DEMO-0001, received Mar 11, 2025, Needs a person.",
    "Possible duplicate. Same sender and same invoice number as (no subject), received Mar 10, 2025, New.",
  ]);
  expect(
    marksOf(first).map((found) => found.querySelector("a")?.textContent),
  ).toEqual(["Invoice DEMO-0001", "(no subject)"]);
  // None: no mark.
  expect(marksOf(alone)).toEqual([]);
  // A mark is words and a sentence, and no pill; it stands on its own
  // ground while its email is not finished, and is quiet once it is.
  for (const item of [first, second, bare]) {
    for (const found of marksOf(item)) {
      expect(found.className, item.id).toBe("row-duplicate");
      expect(found.querySelector(".pill"), item.id).toBeNull();
    }
  }
  for (const item of [finished, set]) {
    expect(marksOf(item).map((found) => found.className)).toEqual([
      "row-duplicate quiet",
    ]);
  }
  expect(marksOf(finished)[0]?.textContent).toBe(
    "Possible duplicate. Same sender and same invoice number as Invoice GW-1006, received Mar 10, 2025, Set aside.",
  );
  // The state's words are the table's.
  expect(marksOf(second)[0]?.textContent).toContain(EMAIL.proposed.text);

  // No text says that two emails are the same invoice: "same invoice"
  // stands only where " number" follows it, and nothing says "likely".
  const text = document.body.textContent ?? "";
  expect(text).toMatch(/same invoice number/);
  expect(text).not.toMatch(/same invoice(?! number)/i);
  expect(text).not.toMatch(/likely/i);
  for (const name of ["InvoiceInbox.tsx", "InvoiceInboxNextStep.tsx"]) {
    const code = source(name)
      .replace(/\/\*[\s\S]*?\*\//g, "")
      .replace(/^\s*\/\/.*$/gm, "");
    expect(code, name).not.toMatch(/likely/i);
    expect(code, name).not.toMatch(/same\s+invoice(?!\s+number)/i);
    expect(code, name).not.toMatch(/dangerouslySetInnerHTML|innerHTML/);
  }
});

// protects=I2-28, the spec's part 4 and its decision 27: an opened email says which other email matches it and which bill that one led to, and a person who may can say, after a question, that the two are different invoices: the command goes out on the second press, since it cannot be undone;
// fails_when=the opened email does not hold the mark under its head, with the bill where the other led to one; the button "These are different invoices" is missing for one of the three roles, or stands for a read-only person; pressing it sends anything, or does not open the question with its sentence and the keyboard's place on it; "Record as different invoices" sends the command more than once, with other ids than the two, or with the two the wrong way round; Cancel sends anything, does not bring the button back or leaves the keyboard's place elsewhere; the email and the list are not asked again after the command; a refusal that settles nothing closes the question; `WAITING_KEY` is invalidated; or the mark of a finished email is not quiet;
// no_claim=requests are stubbed.
test("an opened email names the other and its bill, and calling two different asks before it sends", async () => {
  const first = email(1, "approved", { subject: "Invoice DEMO-0001" });
  const third = email(3, "new", { subject: "" });
  const opened = email(2, "needs_person", {
    subject: "Invoice DEMO-0001",
    reason: "no association is named",
    possible_duplicates: [other(first), other(third)],
  });
  const marked = (others: Email[]): Detail =>
    detail(opened, {
      duplicate_details: others.map((item) => ({
        email: other(item),
        bill: item === first ? BILL : null,
      })),
    });
  const sentence =
    "This records that the two emails are different invoices. Neither will be marked as a possible duplicate of the other again. This cannot be undone.";

  // A read-only person reads the marks and is offered no button.
  for (const role of ROLES) {
    stubFetch({
      [LIST]: () => json(200, page([opened])),
      [detailOf(opened)]: () => json(200, marked([first, third])),
    });
    const view = await open(staff(role), opened);
    const block = pane().querySelector(".possible-duplicates") as HTMLElement;
    // Under the email's head, before its body.
    expect(block.previousElementSibling?.className).toBe("email-head");
    expect(block.nextElementSibling?.className).toBe("email-body");
    expect(
      Array.from(block.querySelectorAll("p.duplicate-note")).map(
        (note) => note.textContent,
      ),
      role,
    ).toEqual([
      "Possible duplicate. Same sender and same invoice number as Invoice DEMO-0001, received Mar 10, 2025, Approved. It led to a bill: Greenway Lawn Care · GW-77 · 1,250.00, Abbott Townhomes.",
      "Possible duplicate. Same sender and same invoice number as (no subject), received Mar 10, 2025, New.",
    ]);
    expect(
      Array.from(block.querySelectorAll("p.duplicate-note a")).map((link) =>
        link.getAttribute("href"),
      ),
    ).toEqual([
      `/invoices/${first.id}?status=all`,
      `/invoices/${third.id}?status=all`,
    ]);
    for (const note of block.querySelectorAll("p.duplicate-note")) {
      // Not finished: on its own ground; and no pill.
      expect(note.className).toBe("duplicate-note");
      expect(note.querySelector(".pill")).toBeNull();
      expect(note.querySelector("strong")?.textContent).toBe(
        "Possible duplicate.",
      );
    }
    expect(
      within(block)
        .queryAllByRole("button")
        .map((button) => button.textContent),
      role,
    ).toEqual(
      role === "read_only"
        ? []
        : ["These are different invoices", "These are different invoices"],
    );
    view.unmount();
    queryClient.clear();
  }

  // The mark of an opened email that is finished is quiet: the class
  // `quiet` beside `duplicate-note`, for each state a finished email has.
  for (const status of [
    "approved",
    "rejected",
    "set_aside",
    "recorded_by_hand",
  ] as const) {
    const finished = email(4, status, {
      subject: "Invoice DEMO-0001",
      possible_duplicates: [other(third)],
    });
    stubFetch({
      [LIST]: () => json(200, page([finished])),
      [detailOf(finished)]: () =>
        json(
          200,
          detail(finished, {
            // What a person did, for the two states a person makes.
            handling:
              status === "set_aside" || status === "recorded_by_hand"
                ? handled(status)
                : null,
            duplicate_details: [{ email: other(third), bill: null }],
          }),
        ),
    });
    const view = await open(staff("manager"), finished);
    expect(
      Array.from(
        pane().querySelectorAll(".possible-duplicates p.duplicate-note"),
      ).map((note) => note.className),
      status,
    ).toEqual(["duplicate-note quiet"]);
    view.unmount();
    queryClient.clear();
  }

  // The question, and the command on the second press.
  let different = false;
  const { calls, seen } = stubFetch({
    [LIST]: () => json(200, page([opened])),
    [detailOf(opened)]: () =>
      json(200, marked(different ? [third] : [first, third])),
    [DIFFERENT]: () => {
      different = true;
      return executed({
        different_invoices_id: "01960000-0000-7000-8000-0000000000dd",
      });
    },
  });
  await open(staff("manager"), opened);
  const waiting = watchWaiting(seen);
  const block = () =>
    pane().querySelector(".possible-duplicates") as HTMLElement;
  const buttons = () =>
    within(block()).getAllByRole("button", {
      name: "These are different invoices",
    });
  const before = seen().length;
  await userEvent.click(buttons()[0] as HTMLElement);

  // Nothing is sent: the question stands in the button's place, with the
  // keyboard's place on its sentence, which is no stop of the Tab key.
  expect(posts(calls)).toEqual([]);
  const question = block().querySelector(".confirm-different") as HTMLElement;
  expect(question.querySelector("p")?.textContent).toBe(sentence);
  expect(document.activeElement).toBe(question.querySelector("p"));
  expect(question.querySelector("p")?.getAttribute("tabindex")).toBe("-1");
  expect(
    within(question)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Record as different invoices", "Cancel"]);
  // One question is open at a time: the other mark keeps its button.
  expect(buttons()).toHaveLength(1);
  // The question stands after the first mark, in its button's place.
  expect(question.previousElementSibling?.textContent).toContain(
    "It led to a bill",
  );

  // Cancel sends nothing, brings the button back, and puts the keyboard's
  // place on it.
  await userEvent.click(
    within(question).getByRole("button", { name: "Cancel" }),
  );
  expect(block().querySelector(".confirm-different")).toBeNull();
  expect(buttons()).toHaveLength(2);
  await waitFor(() => expect(document.activeElement).toBe(buttons()[0]));
  expect(posts(calls)).toEqual([]);
  expect(seen().slice(before)).toEqual([]);

  // The second press sends the command, once, with the opened email and
  // the other.
  await userEvent.click(buttons()[0] as HTMLElement);
  await userEvent.click(
    within(block()).getByRole("button", {
      name: "Record as different invoices",
    }),
  );
  await waitFor(() =>
    expect(block().querySelectorAll("p.duplicate-note")).toHaveLength(1),
  );
  expect(
    (await sentTo(calls, DIFFERENT_PATH)).map((call) => call.payload),
  ).toEqual([{ email_id: opened.id, other_email_id: first.id }]);
  // The email and the list are asked again, and the mark is as the
  // server then gives it.
  expect(seen().slice(before)).toEqual([
    DIFFERENT,
    detailOf(opened),
    `${LIST}?limit=50`,
  ]);
  expect(block().querySelector(".confirm-different")).toBeNull();
  expect(buttons()).toHaveLength(1);
  await waitFor(() => expect(document.activeElement).toBe(heading()));
  // What waits has not changed.
  expect(waiting.stale()).toBe(false);
  waiting.unsubscribe();
});

// protects=I2-28: what the server answers to the command that calls two emails different is said in words, and the question stays open where nothing was settled;
// fails_when=`already_different` or `not_a_pair` leaves the question open or does not ask the email again; a 403 or another refusal closes the question or reads otherwise; after no answer the page does not say so, does not ask the email again, or closes the question though the other email is still marked; or a second press does not send the same call under the same key;
// no_claim=requests are stubbed.
test("each answer to the command that calls two emails different", async () => {
  const first = email(1, "approved");
  const opened = email(2, "new", { possible_duplicates: [other(first)] });
  const marked = detail(opened, {
    duplicate_details: [{ email: other(first), bill: null }],
  });
  const answers: [string, () => Response, string | null, boolean][] = [
    // Settled: the email is asked again, and the question is gone.
    ["already_different", () => refusal(409, "already_different"), null, false],
    ["not_a_pair", () => refusal(409, "not_a_pair"), null, false],
    // Not settled: the question stays open.
    ["forbidden", () => refusal(403, "forbidden"), NOT_ALLOWED, true],
    ["not_found", () => refusal(404, "not_found"), NOT_SAVED, true],
    ["failed", () => refusal(500, "internal_error"), NOT_SAVED, true],
    ["no answer", noAnswer, UNKNOWN, true],
  ];
  for (const [name, respond, text, open_] of answers) {
    const { calls, seen } = stubFetch({
      [LIST]: () => json(200, page([opened])),
      [detailOf(opened)]: () => json(200, marked),
      [DIFFERENT]: respond,
    });
    const view = await open(staff("admin"), opened);
    const waiting = watchWaiting(seen);
    await userEvent.click(
      within(pane()).getByRole("button", {
        name: "These are different invoices",
      }),
    );
    const before = seen().length;
    const press = () =>
      userEvent.click(
        within(pane()).getByRole("button", {
          name: "Record as different invoices",
        }),
      );
    await press();
    if (text === null) {
      await waitFor(() =>
        expect(seen().slice(before), name).toEqual([
          DIFFERENT,
          detailOf(opened),
          `${LIST}?limit=50`,
        ]),
      );
      await waitFor(() =>
        expect(pane().querySelector(".confirm-different"), name).toBeNull(),
      );
      expect(within(pane()).queryByRole("alert"), name).toBeNull();
    } else {
      const alert = await within(pane()).findByRole("alert");
      expect(alert.textContent, name).toBe(text);
      expect(pane().querySelector(".confirm-different"), name).not.toBeNull();
      if (name === "no answer") {
        // The email was asked again, and still names the other: the
        // question stays open, and a second press sends the same call
        // under the same key.
        expect(seen().slice(before), name).toEqual([
          DIFFERENT,
          detailOf(opened),
          `${LIST}?limit=50`,
        ]);
        await waitFor(() =>
          expect(
            within(pane()).getByRole("button", {
              name: "Record as different invoices",
            }),
          ).toHaveProperty("disabled", false),
        );
        await press();
        await waitFor(async () =>
          expect(await sentTo(calls, DIFFERENT_PATH)).toHaveLength(2),
        );
        const [one, two] = await sentTo(calls, DIFFERENT_PATH);
        expect(two).toEqual(one);
      } else {
        expect(seen().slice(before), name).toEqual([DIFFERENT]);
      }
    }
    expect(open_, name).toBe(
      pane().querySelector(".confirm-different") !== null,
    );
    // Calling two emails different changes nothing that waits.
    expect(waiting.stale(), name).toBe(false);
    waiting.unsubscribe();
    view.unmount();
    queryClient.clear();
  }
});

// protects=I2-28 and vendor record rule 6 as the mark has it: the form that records a bill shows the same mark under its heading, with the bill the other email led to, and the mark stops nothing;
// fails_when=the form does not show the mark and the bill under its heading, shows a button with it, or "Record bill" is disabled for it; or the bill is not sent with the mark standing;
// no_claim=requests are stubbed.
test("the form shows the mark and the other's bill under its heading, and is not held back by it", async () => {
  const first = email(1, "approved", { subject: "Invoice DEMO-0001" });
  const opened = email(2, "needs_person", {
    subject: "Invoice DEMO-0001",
    reason: "no association is named",
    possible_duplicates: [other(first)],
  });
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([opened])),
    [detailOf(opened)]: () =>
      json(
        200,
        detail(opened, {
          duplicate_details: [{ email: other(first), bill: BILL }],
        }),
      ),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    [RECORD]: () => refusal(409, "duplicate"),
  });
  await open(staff("manager"), opened);
  await openForm();

  const block = card().querySelector(".possible-duplicates") as HTMLElement;
  expect(block.previousElementSibling?.tagName).toBe("H2");
  expect(block.textContent).toBe(
    "Possible duplicate. Same sender and same invoice number as Invoice DEMO-0001, received Mar 10, 2025, Approved. It led to a bill: Greenway Lawn Care · GW-77 · 1,250.00, Abbott Townhomes.",
  );
  expect(block.querySelector("p")?.className).toBe("duplicate-note");
  // The mark warns: no button stands with it in the form, and the form's
  // own button is as it is without it.
  expect(within(block).queryAllByRole("button")).toEqual([]);
  expect(
    within(card()).getByRole("button", { name: "Record bill" }),
  ).toHaveProperty("disabled", false);
  await fill();
  await pressRecord();
  // The ledger's own key on a vendor's invoice number is what refused.
  expect((await within(card()).findByRole("alert")).textContent).toBe(
    "This vendor already has an invoice with that number.",
  );
  expect(
    (await sentTo(calls, RECORD_PATH)).map((call) => call.payload),
  ).toEqual([PAYLOAD]);
});

// protects=I2-29 and look rule 5: a finished email says what a person did, who did it and when, with the bill where one was recorded, and no longer reads as one that waits;
// fails_when=an email recorded by hand does not show "Recorded by hand" on the green pill, the person, the time in a `time` element whose `datetime` is the value sent, the bill's seven names and values in `dl.recorded-bill`, or the link "Bills of" its association to that association's bills under `status=all`; one set aside does not show "Set aside" on the grey pill, who and when, or "Reason:" with the reason's words; a note is set as HTML; under "Coding" a finished email holds an element of the class `needs-person`, or does not say that the agent could not code it, with the stored reason, or that the agent did not code it; an email set aside while a bill was recorded does not show that bill; or a page writes "Recorded by hand" as a text of its own;
// no_claim=requests are stubbed; the time's words are held by web/src/times.test.tsx and by web/src/words.test.tsx in two zones.
test("a finished email says what a person did, and no longer reads as one that waits", async () => {
  const reason = "no association is named";
  const byHand = detail(email(6, "recorded_by_hand"), {
    handling: handled("recorded_by_hand"),
    coding: detail(HANDED).coding,
  });
  stubFetch({
    [LIST]: () => json(200, page([email(6, "recorded_by_hand")])),
    [detailOf(byHand)]: () => json(200, byHand),
  });
  let view = await open(staff("manager"), byHand);
  // The pill, in the list and in the pane.
  const status = within(pane()).getByText("Status").nextElementSibling;
  expect([status?.textContent, status?.className]).toEqual([
    "Recorded by hand",
    "pill green",
  ]);
  const pill = rowOf(byHand).querySelector(".pill");
  expect([pill?.textContent, pill?.className]).toEqual([
    "Recorded by hand",
    "pill green",
  ]);
  // The part headed "What a person did", under the body.
  const head = within(pane()).getByRole("heading", {
    name: "What a person did",
  });
  expect(head.previousElementSibling?.className).toBe("email-body");
  const part = head.nextElementSibling as HTMLElement;
  expect(part.className).toBe("handled");
  const who = part.querySelector("p") as HTMLElement;
  // The first words are the state's own, from the one table.
  expect(who.textContent).toBe(
    `${EMAIL.recorded_by_hand.text} by manager2@alder.example.com · Dec 1, 2026, 9:03 AM PST`,
  );
  const time = who.querySelector("time");
  expect(time?.getAttribute("datetime")).toBe(AT);
  expect(time?.getAttribute("title")).toBe("2026-12-01 17:03:11 UTC");
  // The bill: seven names and values, with no ticks.
  const list = part.querySelector("dl.recorded-bill") as HTMLElement;
  expect(list.className).toBe("recorded-bill");
  expect(
    Array.from(list.querySelectorAll("dt")).map((term) => [
      term.textContent,
      term.nextElementSibling?.textContent,
    ]),
  ).toEqual([
    ["Association", "Abbott Townhomes"],
    ["Vendor", "Greenway Lawn Care"],
    ["Account", "6100 Landscaping (Operating fund)"],
    ["Invoice number", "GW-77"],
    ["Invoice date", "Mar 10, 2025"],
    ["Amount", "1,250.00"],
    ["Description", "Mowing of the common areas"],
  ]);
  // One link, to the association's bills, every one of them.
  expect(
    within(part)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Bills of Abbott Townhomes", `/associations/${A1}/bills?status=all`],
  ]);
  // Under "Coding": the agent's reason, quietly, and nothing on the amber
  // ground; nothing is offered.
  expect(pane().querySelector(".needs-person")).toBeNull();
  const said = within(pane()).getByText(
    `The agent could not code this email: ${reason}`,
  );
  expect(said.className).toBe("status");
  expect(pane().textContent).not.toContain("Needs a person");
  expect(offered()).toEqual([]);
  view.unmount();
  queryClient.clear();

  // Set aside, for each reason, with no coding: who and when, and the
  // reason's words.
  for (const [words, stored] of REASONS) {
    const aside = detail(email(7, "set_aside"), {
      handling: handled("set_aside", {
        reason: stored as Handling["reason"],
        note: stored === "other" ? "<b>bold</b> & a newsletter" : null,
      }),
    });
    stubFetch({
      [LIST]: () => json(200, page([email(7, "set_aside")])),
      [detailOf(aside)]: () => json(200, aside),
    });
    view = await open(staff("read_only"), aside);
    const shown = within(pane()).getByText("Status").nextElementSibling;
    expect([shown?.textContent, shown?.className]).toEqual([
      "Set aside",
      "pill grey",
    ]);
    const done = within(pane()).getByRole("heading", {
      name: "What a person did",
    }).nextElementSibling as HTMLElement;
    expect(
      Array.from(done.querySelectorAll("p")).map((line) => line.textContent),
      words,
    ).toEqual([
      `${EMAIL.set_aside.text} by manager2@alder.example.com · Dec 1, 2026, 9:03 AM PST`,
      stored === "other"
        ? "Reason: Other: <b>bold</b> & a newsletter"
        : `Reason: ${words}`,
    ]);
    // A note is text: nothing of it is set as HTML.
    expect(done.querySelector("b")).toBeNull();
    expect(done.querySelector("dl")).toBeNull();
    expect(done.querySelector("time")?.getAttribute("datetime")).toBe(AT);
    // It had no coding.
    expect(pane().querySelector(".needs-person")).toBeNull();
    expect(
      within(pane()).getByText("The agent did not code this email.").className,
    ).toBe("status");
    expect(pane().textContent).not.toContain("Not coded yet.");
    expect(offered()).toEqual([]);
    view.unmount();
    queryClient.clear();
  }

  // Set aside while a bill was recorded from it: the bill is shown, and
  // nothing is offered.
  const both = detail(email(7, "set_aside"), {
    handling: handled("set_aside", { reason: "duplicate" }),
    unlinked_bill: BILL,
  });
  stubFetch({
    [LIST]: () => json(200, page([email(7, "set_aside")])),
    [detailOf(both)]: () => json(200, both),
  });
  await open(staff("admin"), both);
  const done = within(pane()).getByRole("heading", {
    name: "What a person did",
  }).nextElementSibling as HTMLElement;
  expect(
    Array.from(done.querySelectorAll("p")).map((line) => line.textContent),
  ).toEqual([
    "Set aside by manager2@alder.example.com · Dec 1, 2026, 9:03 AM PST",
    "Reason: A duplicate",
    "A bill was also recorded from this email.",
  ]);
  expect(done.querySelectorAll("dl.recorded-bill dt")).toHaveLength(7);
  expect(offered()).toEqual([]);
  expect(pane().querySelector(".next-step")).toBeNull();

  // The page writes neither state's words as a text of its own.
  for (const name of ["InvoiceInbox.tsx", "InvoiceInboxNextStep.tsx"]) {
    const code = source(name)
      .replace(/\/\*[\s\S]*?\*\//g, "")
      .replace(/^\s*\/\/.*$/gm, "");
    expect(code, name).not.toContain("Recorded by hand");
    expect(code, name).not.toMatch(/pill (blue|green|amber|grey|red)\b/);
  }
});

// protects=I2-41 and vendor record rules 5 and 6: beside the vendor a person chooses, the form shows that vendor's standing on the reader's own day, as a mark that warns and blocks nothing;
// fails_when=the form's choices are asked with no day, with another day than the reader's, or more than once; with a vendor chosen whose standing is not good, `p.vendor-mark` does not stand directly after the Vendor field with one amber pill and the words `standingState` gives, the two that expire soon with the answer's own number of days; the field is not described by the mark, or is labelled with more than "Vendor"; the mark does not change with the choice; something is drawn for a vendor in good standing, for a null standing or while none is chosen; "Record bill" is disabled with the mark standing; or the payload sent holds a field for the standing, or anything but the seven;
// no_claim=requests are stubbed, and the reader's day is replaced by a fixed one, 2026-12-15: that the server tells each standing on the day handed in is held by its own tests.
test("the form shows the chosen vendor's standing as a mark, which warns and blocks nothing", async () => {
  const { calls, seen } = stubFetch({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () => json(200, detail(NEW)),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    [RECORD]: () => executed(BILL_RESULT),
    [RECORDED]: () => executed(RECORDED_RESULT),
  });
  await open(staff("manager"), NEW);
  await openForm();
  // Asked once, with the reader's day and no other.
  expect(seen().filter((call) => call.includes(OPTIONS_PATH))).toEqual([
    ASKED_OPTIONS,
  ]);

  const select = () => field("Vendor") as HTMLSelectElement;
  const mark = () => card().querySelector("p.vendor-mark");
  // While none is chosen: nothing.
  expect(mark()).toBeNull();
  expect(select().getAttribute("aria-describedby")).toBeNull();
  // The field is labelled "Vendor" alone.
  expect(within(card()).getByRole("combobox", { name: "Vendor" })).toBe(
    select(),
  );

  const words: Record<string, string | null> = {
    "Greenway Lawn Care": null,
    "Harbor Roofing": "No tax form on file",
    "Ironside Plumbing": "Insurance expires within 45 days",
    "Juniper Paving": "License expires within 45 days",
    "Kestrel Electric": "Insurance expired",
    "Larch Painting": "License expired",
    "Maple Pool Care": null,
    "Nettle Gutters": "No liability insurance on file",
    "Osprey Fencing": "Insurance below what is required",
  };
  for (const entry of OPTIONS.vendors) {
    await userEvent.selectOptions(select(), entry.name);
    const expected = standingState(entry.standing);
    expect(expected?.text ?? null, entry.name).toBe(words[entry.name]);
    if (expected === null) {
      // In good standing, and with no standing: nothing is drawn.
      expect(mark(), entry.name).toBeNull();
      expect(select().getAttribute("aria-describedby"), entry.name).toBeNull();
    } else {
      // Directly after the field, in an element of its own: one pill,
      // amber, with the table's words, and nothing else.
      const drawn = mark() as HTMLElement;
      expect(select().closest("label")?.nextElementSibling, entry.name).toBe(
        drawn,
      );
      expect(drawn.children, entry.name).toHaveLength(1);
      const pill = drawn.firstElementChild as HTMLElement;
      expect([pill.textContent, pill.className], entry.name).toEqual([
        expected.text,
        "pill amber",
      ]);
      expect(pill.className).toBe(pillClass(expected));
      expect(drawn.textContent, entry.name).toBe(expected.text);
      // It describes the field, and is no part of its label.
      expect(select().getAttribute("aria-describedby"), entry.name).toBe(
        drawn.id,
      );
      expect(drawn.id).not.toBe("");
      expect(select().closest("label")?.contains(drawn)).toBe(false);
      expect(
        within(card()).getByRole("combobox", { name: "Vendor" }),
        entry.name,
      ).toBe(select());
    }
    // It warns and blocks nothing.
    expect(
      within(card()).getByRole("button", { name: "Record bill" }),
      entry.name,
    ).toHaveProperty("disabled", false);
  }
  // No vendor chosen again: nothing.
  await userEvent.selectOptions(select(), "");
  expect(mark()).toBeNull();

  // With the mark standing, the bill is sent with its seven fields and no
  // other.
  await fill();
  await userEvent.selectOptions(select(), "Harbor Roofing");
  expect(mark()?.textContent).toBe("No tax form on file");
  await pressRecord();
  await waitFor(() =>
    expect(posts(calls)).toEqual([RECORD_PATH, RECORDED_PATH]),
  );
  const [sent] = await sentTo(calls, RECORD_PATH);
  expect(sent?.payload).toEqual({ ...PAYLOAD, vendor_id: vendor(2) });
  expect(Object.keys(sent?.payload ?? {}).sort()).toEqual(
    [
      "amount_cents",
      "association_id",
      "description",
      "expense_account_id",
      "invoice_date",
      "invoice_number",
      "vendor_id",
    ].sort(),
  );
});

// protects=I2-25: what the form says while its choices load, when they fail, and where no association has a ledger;
// fails_when=the card does not say "Loading the form…" while the choices are on their way, "Could not load the form." with "Try again" when they fail, or "No association has a ledger yet." with no button to record where the answer holds no association; or "Try again" does not ask again;
// no_claim=requests are stubbed.
test("the form says when its choices load, fail, or hold no association", async () => {
  let answer: (response: Response) => void = () => {};
  let asked = 0;
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () => json(200, detail(NEW)),
    [`GET ${OPTIONS_PATH}`]: () => {
      asked += 1;
      if (asked === 1) {
        return new Promise<Response>((resolve) => {
          answer = resolve;
        });
      }
      return json(200, {
        associations: [],
        vendors: OPTIONS.vendors,
        default_terms_days: 30,
      });
    },
  });
  await open(staff("manager"), NEW);
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Record the bill by hand" }),
  );
  // On their way.
  expect(within(card()).getByText("Loading the form…")).toBeTruthy();
  expect(
    within(card()).queryByRole("button", { name: "Record bill" }),
  ).toBeNull();
  // Failed.
  answer(json(500, { detail: "failed" }));
  const alert = await within(card()).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the form. Try again");
  expect(
    within(card()).queryByRole("button", { name: "Record bill" }),
  ).toBeNull();
  // Asked again: no association has a ledger, and nothing to record with.
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(
    await within(card()).findByText("No association has a ledger yet."),
  ).toBeTruthy();
  expect(asked).toBe(2);
  expect(
    within(card())
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Cancel"]);
  expect(within(card()).queryByLabelText("Association")).toBeNull();
  expect(posts(calls)).toEqual([]);
});

// protects=I2-42, look rule 4 and work rule 2: the page says that what waits has changed exactly when it may have: once for a run of commands, after the email and the list were asked again, and never for a refusal, a Cancel or a reading;
// fails_when=`WAITING_KEY` is not invalidated once, after the list was asked again, when "Record bill" was carried out in both parts, or when "Set this email aside" was carried out or brought no answer, or when "Finish this email" brought no answer; it is invalidated when a form was opened and cancelled or when the page was only read; or the page asks anything for the counts itself;
// no_claim=requests are stubbed and no shell is drawn, so nothing is asked for the counts: that the shell asks its reading again when the key is invalidated is held by the shell's test. The runs whose first part was refused, whose second part failed, and the calling of two emails different are held by the tests above.
test("the page says that what waits has changed after a run that may have changed it, and at no other time", async () => {
  // "Record bill", carried out in both parts.
  {
    let recorded = false;
    const { seen, seenAll } = stubFetch({
      [LIST]: () =>
        json(200, page([recorded ? email(1, "recorded_by_hand") : NEW])),
      [detailOf(NEW)]: () =>
        json(
          200,
          recorded
            ? detail(email(1, "recorded_by_hand"), {
                handling: handled("recorded_by_hand"),
              })
            : detail(NEW),
        ),
      [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
      [RECORD]: () => executed(BILL_RESULT),
      [RECORDED]: () => {
        recorded = true;
        return executed(RECORDED_RESULT);
      },
    });
    const view = await open(staff("manager"), NEW);
    const waiting = watchWaiting(seen);
    // Reading the list and an email changes nothing that waits; neither
    // does a form that is opened and cancelled, or the other one.
    expect(waiting.stale()).toBe(false);
    await openForm();
    await userEvent.click(
      within(card()).getByRole("button", { name: "Cancel" }),
    );
    await userEvent.click(
      within(pane()).getByRole("button", { name: "Set aside" }),
    );
    await userEvent.click(
      within(pane()).getByRole("button", { name: "Cancel" }),
    );
    expect(waiting.stale()).toBe(false);
    expect(waiting.listsWhenStale).toEqual([]);

    await openForm();
    await fill();
    await pressRecord();
    await within(pane()).findByText("What a person did");
    await waitFor(() => expect(waiting.stale()).toBe(true));
    // Once for the two commands, after the list was asked again.
    expect(waiting.listsWhenStale).toEqual([2]);
    expect(waiting.lists()).toBe(2);
    // The page asked nothing for the counts itself.
    expect(seenAll().filter((call) => call.includes("/api/work/"))).toEqual([]);
    waiting.unsubscribe();
    view.unmount();
    queryClient.clear();
  }

  // "Set this email aside": carried out, and with no answer.
  for (const respond of [
    () => executed({ handling_id: RECORDED_RESULT.handling_id }),
    noAnswer,
  ]) {
    let sent = false;
    const { seen, seenAll } = stubFetch({
      [LIST]: () => json(200, page([sent ? email(1, "set_aside") : NEW])),
      [detailOf(NEW)]: () =>
        json(
          200,
          sent
            ? detail(email(1, "set_aside"), { handling: handled("set_aside") })
            : detail(NEW),
        ),
      [SET_ASIDE]: () => {
        sent = true;
        return respond();
      },
    });
    const view = await open(staff("manager"), NEW);
    const waiting = watchWaiting(seen);
    await userEvent.click(
      within(pane()).getByRole("button", { name: "Set aside" }),
    );
    await userEvent.click(
      within(pane()).getByRole("button", { name: "Set this email aside" }),
    );
    await within(pane()).findByText("What a person did");
    await waitFor(() => expect(waiting.stale()).toBe(true));
    expect(waiting.listsWhenStale).toEqual([2]);
    expect(seenAll().filter((call) => call.includes("/api/work/"))).toEqual([]);
    waiting.unsubscribe();
    view.unmount();
    queryClient.clear();
  }

  // "Finish this email" with no answer: the email is asked again, the
  // page says so, and what waits may have changed.
  {
    const unnamed = detail(NEW, { unlinked_bill: BILL });
    const { seen, calls } = stubFetch({
      [LIST]: () => json(200, page([NEW])),
      [detailOf(NEW)]: () => json(200, unnamed),
      [RECORDED]: noAnswer,
    });
    await open(staff("manager"), NEW);
    const waiting = watchWaiting(seen);
    await userEvent.click(
      within(pane()).getByRole("button", { name: "Finish this email" }),
    );
    expect((await within(pane()).findByRole("alert")).textContent).toBe(
      UNKNOWN,
    );
    await waitFor(() => expect(waiting.stale()).toBe(true));
    expect(waiting.listsWhenStale).toEqual([2]);
    expect(posts(calls)).toEqual([RECORDED_PATH]);
    // The button stands, and can be pressed again.
    expect(offered()).toEqual(["Finish this email"]);
    waiting.unsubscribe();
  }
});

// protects=I2-43 and the spec's part 1: a page that is drawn after a bill was recorded from an email by hand offers no Approve on that email, so that the page leads to no second bill of it, and still lets the agent's proposal be rejected;
// fails_when=an email that is to decide and holds an `unlinked_bill`, or one a person finished whose proposal waits, offers Approve to one of the three roles or lacks Reject; the sentence that says why is missing; Reject does not send the rejection of that proposal as today; or anything else is sent;
// no_claim=requests are stubbed. Two orders stay open, which the spec's known limits say: an approval sent around the page, through the API or from a page that was drawn before the bill was recorded, which `approve_proposal` carries out; and a form that was drawn while the email was new and is sent after the agent coded the email and a person approved the coding.
test("an email with a bill recorded by hand offers no Approve, and its proposal can be rejected", async () => {
  const cases: [string, Detail, string[], string][] = [
    [
      "to decide, with a bill it does not name yet",
      detail(PROPOSED, { unlinked_bill: BILL }),
      ["Reject", "Finish this email"],
      "A bill was already recorded from this email by hand. The agent's proposal can be rejected.",
    ],
    [
      "finished, with a proposal that waits",
      detail(email(2, "recorded_by_hand"), {
        handling: handled("recorded_by_hand"),
        coding: coded(2, "pending"),
      }),
      ["Reject"],
      "A person finished this email. The agent's proposal can be rejected.",
    ],
  ];
  for (const role of MAY) {
    for (const [name, shown, offers, sentence] of cases) {
      const where = `${role}: ${name}`;
      const { calls } = stubFetch({
        [LIST]: () => json(200, page([email(2, shown.status)])),
        [detailOf(shown)]: () => json(200, shown),
        [REJECT]: () =>
          executed({
            proposal_id: proposal(2, "rejected").id,
            status: "rejected",
          }),
      });
      const view = await open(staff(role), shown);
      expect(offered(), where).toEqual(offers);
      expect(
        within(pane()).queryByRole("button", { name: "Approve" }),
      ).toBeNull();
      expect(within(pane()).getByText(sentence).className, where).toBe(
        "status",
      );
      // The proposal's fields are shown, as a proposal's are.
      expect(pane().querySelector("dl.coding"), where).not.toBeNull();
      // Reject sends the rejection, as today.
      await userEvent.click(
        within(pane()).getByRole("button", { name: "Reject" }),
      );
      await userEvent.click(
        within(pane()).getByRole("button", { name: "Record rejection" }),
      );
      await waitFor(() => expect(posts(calls), where).toEqual([REJECT_PATH]));
      expect(
        (await sentTo(calls, REJECT_PATH)).map((call) => call.payload),
        where,
      ).toEqual([{ proposal_id: proposal(2, "pending").id }]);
      expect(posts(calls).includes(APPROVE_PATH)).toBe(false);
      view.unmount();
      queryClient.clear();
    }
  }
});

// --- When it is due (docs/specs/w1-when-it-is-due.md, W1-36) ----------------

const DUE_DAY_PATH = "/api/commands/record_vendor_bill_due_day";
const DUE_DAY = `POST ${DUE_DAY_PATH}`;
const DUE_DAY_RESULT = { due_day_id: "01960000-0000-7000-8000-0000000000dd" };
// The day a person types into **Due**: fifteen days after the invoice day
// `fill` types.
const DUE_ON = "2025-03-25";
// The bill the ledger's command names in its result. It is not the bill
// the stubbed readings of an email hold, so that a test can tell which of
// the two a due day was sent for.
const RESULT_BILL_ID = "01960000-0000-7000-8000-0000000000b7";
const EMPTY_DUE =
  "Leave empty for Net 30, the default: due 30 days after the invoice date.";
const DUE_BEFORE_INVOICE = "The due day cannot be before the invoice date.";
const DUE_NOT_RECORDED =
  "The due day was not recorded. The bill reads as due 30 days after its invoice date.";
const DUE_NOT_KNOWN = "Whether the due day was recorded is not known.";
const DUE_NOT_SENT =
  "The due day was not sent. The bill for this email was recorded by another call.";

const typeDue = (day: string) =>
  fireEvent.change(field("Due"), { target: { value: day } });

/** The due day's own line of the pane, or null. */
const dueLine = () => pane().querySelector<HTMLElement>("p.due-day-line");
/** Its words, without its button's. */
const dueWords = () => dueLine()?.firstChild?.textContent ?? null;
const tryAgain = () =>
  within(pane()).queryByRole<HTMLButtonElement>("button", {
    name: "Try again",
  });
const finishButton = () =>
  within(pane()).queryByRole<HTMLButtonElement>("button", {
    name: "Finish this email",
  });
/** What every alert of the pane says, in the page's order, each without
 * the words of a button in it. */
const paneAlerts = () =>
  within(pane())
    .queryAllByRole("alert")
    .map((alert) => alert.firstChild?.textContent ?? "");

/** The key the page gives a due day for a bill: the person, the command
 * and the bill, and the payload. Asked after the page sent it, it is the
 * key the page made for exactly that payload. */
function dueDayKey(user: StaffUser, bill_id: string, due_date: string) {
  return keyFor(
    { userId: user.id, command: "record_vendor_bill_due_day", rowId: bill_id },
    { bill_id, due_date },
  );
}

/** The email NEW as its reading gives it: new until its bill is recorded,
 * then with that bill under its key, and recorded by hand once it names
 * the bill. */
function emailOf(state: { billed: boolean; named: boolean }): Detail {
  return state.named
    ? detail(email(1, "recorded_by_hand"), {
        handling: handled("recorded_by_hand"),
      })
    : detail(NEW, { unlinked_bill: state.billed ? BILL : null });
}

// protects=W1-36 and W1-44: the form that records a bill by hand holds the field "Due" after "Invoice date", optional, with one line beside it that says before a day is typed what an empty field means: the bill then has the default terms, and that day is assumed. Every number of that line, and of the due day's own line after a refusal, is the one the server sent with the form's choices, and the page writes none of its own;
// fails_when=the field is missing, stands elsewhere, is required or is no date field, its line is missing, is part of its label or does not describe it, the line reads otherwise than "Leave empty for Net 30, the default: due 30 days after the invoice date.", an answer of 45 days still reads 30 in the line or in the due day's line after a refusal, or the words "the default" are left off;
// no_claim=requests are stubbed: that the server sends its own setting is the server's test of the form's choices. How the field and its line stand is judged from photograph `79`.
test("the form holds Due after Invoice date, and says what an empty Due means in the server's own numbers", async () => {
  const user = staff("manager");
  for (const [days, line, refused] of [
    [30, EMPTY_DUE, DUE_NOT_RECORDED],
    [
      45,
      "Leave empty for Net 45, the default: due 45 days after the invoice date.",
      "The due day was not recorded. The bill reads as due 45 days after its invoice date.",
    ],
  ] as const) {
    const state = { billed: false, named: false };
    const { calls } = stubFetch({
      [LIST]: () => json(200, page([NEW])),
      [detailOf(NEW)]: () => json(200, emailOf(state)),
      [`GET ${OPTIONS_PATH}`]: () =>
        json(200, { ...OPTIONS, default_terms_days: days }),
      [RECORD]: () => {
        state.billed = true;
        return executed(BILL_RESULT);
      },
      [RECORDED]: () => {
        state.named = true;
        return executed(RECORDED_RESULT);
      },
      [DUE_DAY]: () => refusal(409, "due_before_invoice"),
    });
    const view = await open(user, NEW);
    await openForm();

    // The field: after "Invoice date" and before "Amount", a date field
    // that is empty and not required, named by its label alone.
    const labels = Array.from(card().querySelectorAll("label")).map(
      (label) => label.firstChild?.textContent,
    );
    expect(labels.slice(3, 6), String(days)).toEqual([
      "Invoice date",
      "Due",
      "Amount",
    ]);
    const due = field("Due") as HTMLInputElement;
    expect(due.type).toBe("date");
    expect(due.required).toBe(false);
    expect(due.value).toBe("");
    expect(within(card()).getAllByLabelText("Due")).toEqual([due]);
    expect(due.closest("label")?.textContent).toBe("Due");
    // Its line: in an element of its own directly after the field's
    // label, which describes the field and is no part of its name. It
    // stands before a day is typed.
    const note = card().querySelector("p.field-note") as HTMLElement;
    expect(card().querySelectorAll("p.field-note")).toHaveLength(1);
    expect(note.textContent, String(days)).toBe(line);
    expect(due.closest("label")?.nextElementSibling).toBe(note);
    expect(note.nextElementSibling).toBe(field("Amount").closest("label"));
    expect(due.getAttribute("aria-describedby")).toBe(note.id);
    expect(note.id).not.toBe("");
    // The line is no alert and holds no pill: it says what an empty
    // field means, and marks nothing.
    expect(note.getAttribute("role")).toBeNull();
    expect(note.querySelector(".pill")).toBeNull();

    // With a day typed, and the bill's own command refused: the due
    // day's line says what the bill then reads as, with the same number.
    await fill();
    typeDue(DUE_ON);
    await pressRecord();
    await waitFor(() => expect(dueLine()).not.toBeNull());
    expect(dueWords(), String(days)).toBe(refused);
    expect(posts(calls)).toEqual([RECORD_PATH, RECORDED_PATH, DUE_DAY_PATH]);
    view.unmount();
    queryClient.clear();
  }
});

// protects=W1-36, Bills page rule 1 and due-day rule 11: with "Due" empty the form sends the two commands it sent and no other; with a day it sends a third, `record_vendor_bill_due_day`, for the bill the first command's result names, once the second is answered, under a key of the person, the command and the bill; the ledger's command holds no due day; a day before the invoice day says so and sends nothing; and what waits is said to have changed once for the run;
// fails_when=an empty "Due" sends a third command or a field more in the ledger's payload; a day is sent in the ledger's payload, before `mark_email_recorded` is answered, for another bill than the one the first result names, under a key that is not the bill's, twice, or not at all; a day before the invoice day is sent, or is refused with other words; the invoice day itself is refused; the email and the list are asked twice for the run or not at all; or `WAITING_KEY` is invalidated more than once, or before the list was asked again;
// no_claim=requests are stubbed: that the server stores the day for that bill is `server/ledger/tests/test_due_day.py`'s, and the bill's row on the Bills page the inbox's own browser file's.
test("with a day in Due the form sends a third command for the bill, after the email's, and none with it empty", async () => {
  const user = staff("accountant");

  // "Due" left empty: the two commands, and nothing to the third's path.
  {
    const state = { billed: false, named: false };
    const { calls, seen } = stubFetch({
      [LIST]: () => json(200, page([NEW])),
      [detailOf(NEW)]: () => json(200, emailOf(state)),
      [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
      [RECORD]: () => {
        state.billed = true;
        return executed(BILL_RESULT);
      },
      [RECORDED]: () => {
        state.named = true;
        return executed(RECORDED_RESULT);
      },
      [DUE_DAY]: () => executed(DUE_DAY_RESULT),
    });
    const view = await open(user, NEW);
    await openForm();
    await fill();
    expect(field("Due").value).toBe("");
    const before = seen().length;
    await pressRecord();
    await within(pane()).findByText("What a person did");
    expect(posts(calls)).toEqual([RECORD_PATH, RECORDED_PATH]);
    expect(seen().slice(before)).toEqual([
      RECORD,
      RECORDED,
      detailOf(NEW),
      `${LIST}?limit=50`,
    ]);
    expect((await sentTo(calls, RECORD_PATH))[0]?.payload).toEqual(PAYLOAD);
    expect(dueLine()).toBeNull();
    expect(within(pane()).queryByRole("alert")).toBeNull();
    view.unmount();
    queryClient.clear();
  }

  // A day before the invoice day: the page says so and sends nothing,
  // and the form stays as it was filled.
  const state = { billed: false, named: false };
  let release: (response: Response) => void = () => {};
  const second = new Promise<Response>((resolve) => {
    release = resolve;
  });
  const { calls, seen } = stubFetch({
    [LIST]: () =>
      json(200, page([state.named ? email(1, "recorded_by_hand") : NEW])),
    [detailOf(NEW)]: () => json(200, emailOf(state)),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    [RECORD]: () => {
      state.billed = true;
      return executed({ ...BILL_RESULT, bill_id: RESULT_BILL_ID });
    },
    [RECORDED]: () => second,
    [DUE_DAY]: () => executed(DUE_DAY_RESULT),
  });
  await open(user, NEW);
  const waiting = watchWaiting(seen);
  await openForm();
  await fill();
  typeDue("2025-03-09");
  await pressRecord();
  const said = await within(card()).findByRole("alert");
  expect(said.textContent).toBe(DUE_BEFORE_INVOICE);
  expect(posts(calls)).toEqual([]);
  expect(typed()).toEqual({ ...FILLED, Due: "2025-03-09" });
  expect(waiting.stale()).toBe(false);

  // A day on or after it is sent. The first two go as they went: the
  // ledger's command with its seven fields and no due day, under the
  // email's key, and then the command that names the bill.
  typeDue(DUE_ON);
  const before = seen().length;
  await pressRecord();
  await waitFor(() =>
    expect(posts(calls)).toEqual([RECORD_PATH, RECORDED_PATH]),
  );
  // While the second is on its way the third is not sent.
  await new Promise((resolve) => setTimeout(resolve, 20));
  expect(posts(calls)).toEqual([RECORD_PATH, RECORDED_PATH]);
  expect(seen().slice(before)).toEqual([RECORD, RECORDED]);
  expect(await sentTo(calls, RECORD_PATH)).toEqual([
    { idempotency_key: `invoice-inbox:bill:${NEW.id}`, payload: PAYLOAD },
  ]);
  expect(
    Object.keys((await sentTo(calls, RECORD_PATH))[0]?.payload ?? {}).sort(),
  ).toEqual(Object.keys(PAYLOAD).sort());

  // The second is answered: the third goes out, for the bill the first
  // command's result named and the day that was typed, and then the
  // email and the list are asked again, once.
  state.named = true;
  release(executed(RECORDED_RESULT));
  await within(pane()).findByText("What a person did");
  expect(posts(calls)).toEqual([RECORD_PATH, RECORDED_PATH, DUE_DAY_PATH]);
  expect(seen().slice(before)).toEqual([
    RECORD,
    RECORDED,
    DUE_DAY,
    detailOf(NEW),
    `${LIST}?limit=50`,
  ]);
  const given = await sentTo(calls, DUE_DAY_PATH);
  expect(given.map((one) => one.payload)).toEqual([
    { bill_id: RESULT_BILL_ID, due_date: DUE_ON },
  ]);
  // Under the key of the person, the command and the bill.
  expect(given[0]?.idempotency_key).toBe(
    dueDayKey(user, RESULT_BILL_ID, DUE_ON),
  );
  expect(given[0]?.idempotency_key).toMatch(/^[0-9a-f-]{36}$/);
  expect(given[0]?.idempotency_key).not.toBe(
    (await sentTo(calls, RECORDED_PATH))[0]?.idempotency_key,
  );
  // What waits is said to have changed once for the run, after the list
  // was asked again: the due day adds no saying of its own.
  await waitFor(() => expect(waiting.stale()).toBe(true));
  expect(waiting.listsWhenStale).toEqual([waiting.lists()]);
  waiting.unsubscribe();
  // All three were carried out: the form is gone, the email is finished,
  // and the pane says nothing of a due day.
  expect(card()).toBeNull();
  expect(dueLine()).toBeNull();
  expect(within(pane()).queryByRole("alert")).toBeNull();
  expect(tryAgain()).toBeNull();
  expect(offered()).toEqual([]);
  queryClient.clear();
});

// protects=W1-36: only a day before the invoice day is held back by the page: the invoice day itself is a due day the form sends, as the command takes it;
// fails_when=a due day that is the invoice day is refused by the page, or is sent as another day;
// no_claim=requests are stubbed: that the command carries such a day out is the server's test.
test("a due day that is the invoice day is sent", async () => {
  const state = { billed: false, named: false };
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () => json(200, emailOf(state)),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    [RECORD]: () => {
      state.billed = true;
      return executed(BILL_RESULT);
    },
    [RECORDED]: () => {
      state.named = true;
      return executed(RECORDED_RESULT);
    },
    [DUE_DAY]: () => executed(DUE_DAY_RESULT),
  });
  await open(staff("admin"), NEW);
  await openForm();
  await fill();
  typeDue("2025-03-10");
  await pressRecord();
  await within(pane()).findByText("What a person did");
  expect(posts(calls)).toEqual([RECORD_PATH, RECORDED_PATH, DUE_DAY_PATH]);
  expect((await sentTo(calls, DUE_DAY_PATH)).map((one) => one.payload)).toEqual(
    [{ bill_id: BILL.id, due_date: "2025-03-10" }],
  );
  expect(within(pane()).queryByRole("alert")).toBeNull();
  queryClient.clear();
});

// protects=W1-36 and due-day rule 11: the due day is the bill's, so it is sent whenever the bill was recorded, also when the command that has the email name its bill was refused or brought no answer; after no answer the email is asked again before the third is sent, and is not asked a second time for the run. Where the third is then carried out the page says what it said of the email, with "Finish this email", and nothing of a due day;
// fails_when=the third command is not sent once `mark_email_recorded` was refused or brought no answer, is sent before that answer, or after no answer is sent before the email was asked again; the email or the list is asked twice for the run; the words "The bill was recorded. The email does not name it yet." or "Finish this email" are missing; a line of the due day stands though the day was recorded; `WAITING_KEY` is invalidated more than once; or, where the email could not be asked again after no answer, the third is sent all the same, or its line and "Try again" are missing;
// no_claim=requests are stubbed. Where the email could not be asked again the page sends no due day and offers "Try again": the spec leaves that case open, and the build's log of choices says so.
test("the due day is sent though the email's command failed, after the email was asked again where no answer came", async () => {
  const user = staff("manager");
  const failures: [string, () => Response, string[]][] = [
    [
      "refused",
      () => refusal(409, "no_bill"),
      [RECORD, RECORDED, DUE_DAY, detailOf(NEW), `${LIST}?limit=50`],
    ],
    [
      "refused for the role",
      () => refusal(403, "forbidden"),
      [RECORD, RECORDED, DUE_DAY, detailOf(NEW), `${LIST}?limit=50`],
    ],
    [
      // The email is asked again before anything more is sent, and not a
      // second time after the third.
      "no answer",
      noAnswer,
      [RECORD, RECORDED, detailOf(NEW), `${LIST}?limit=50`, DUE_DAY],
    ],
  ];
  for (const [name, respond, asked] of failures) {
    const state = { billed: false, named: false };
    const { calls, seen } = stubFetch({
      [LIST]: () => json(200, page([NEW])),
      [detailOf(NEW)]: () => json(200, emailOf(state)),
      [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
      [RECORD]: () => {
        state.billed = true;
        return executed({ ...BILL_RESULT, bill_id: RESULT_BILL_ID });
      },
      [RECORDED]: () => respond(),
      [DUE_DAY]: () => executed(DUE_DAY_RESULT),
    });
    const view = await open(user, NEW);
    const waiting = watchWaiting(seen);
    await openForm();
    await fill();
    typeDue(DUE_ON);
    const before = seen().length;
    await pressRecord();
    await waitFor(() => expect(finishButton(), name).not.toBeNull());

    // The third was sent all the same, for the bill the first named.
    expect(posts(calls), name).toEqual([
      RECORD_PATH,
      RECORDED_PATH,
      DUE_DAY_PATH,
    ]);
    expect(seen().slice(before), name).toEqual(asked);
    expect(
      (await sentTo(calls, DUE_DAY_PATH)).map((one) => one.payload),
      name,
    ).toEqual([{ bill_id: RESULT_BILL_ID, due_date: DUE_ON }]);
    // It was carried out: the page says what it said of the email, with
    // its one button, and nothing of a due day.
    expect(paneAlerts(), name).toEqual([NOT_NAMED]);
    expect(dueLine(), name).toBeNull();
    expect(tryAgain(), name).toBeNull();
    expect(offered(), name).toEqual(["Finish this email"]);
    expect(card(), name).toBeNull();
    // Said once, after the list was asked again.
    await waitFor(() => expect(waiting.stale(), name).toBe(true));
    expect(waiting.listsWhenStale, name).toEqual([waiting.lists()]);
    waiting.unsubscribe();
    view.unmount();
    queryClient.clear();
  }

  // No answer, and the email cannot be asked again: nothing more is
  // sent. The due day's line stands with its own way to try again, which
  // sends the third alone.
  const state = { billed: false, named: false };
  let down = false;
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () =>
      down ? json(500, { detail: "down" }) : json(200, emailOf(state)),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    [RECORD]: () => {
      state.billed = true;
      down = true;
      return executed({ ...BILL_RESULT, bill_id: RESULT_BILL_ID });
    },
    [RECORDED]: noAnswer,
    [DUE_DAY]: () => executed(DUE_DAY_RESULT),
  });
  await open(user, NEW);
  await openForm();
  await fill();
  typeDue(DUE_ON);
  await pressRecord();
  await waitFor(() => expect(dueLine()).not.toBeNull());
  expect(posts(calls)).toEqual([RECORD_PATH, RECORDED_PATH]);
  expect(dueWords()).toBe(DUE_NOT_RECORDED);
  expect(paneAlerts()).toEqual([DUE_NOT_RECORDED, NOT_NAMED]);
  await userEvent.click(tryAgain() as HTMLElement);
  await waitFor(() => expect(dueLine()).toBeNull());
  expect(posts(calls)).toEqual([RECORD_PATH, RECORDED_PATH, DUE_DAY_PATH]);
  expect((await sentTo(calls, DUE_DAY_PATH)).map((one) => one.payload)).toEqual(
    [{ bill_id: RESULT_BILL_ID, due_date: DUE_ON }],
  );
  expect(paneAlerts()).toEqual([NOT_NAMED]);
  queryClient.clear();
});

// protects=W1-36 and due-day rule 11: each of the two says its own failure and has its own way to try again, and neither waits for the other. A third command that was refused or brought no answer leaves a line of its own under the head of the opened email, with "Try again", whatever the email's command came to; "Try again" sends the third alone, with the same payload under the same key, and its line goes when it is carried out; "Finish this email" sends the second alone and leaves the due day's line as it was; while either request is on its way both buttons are disabled;
// fails_when=the due day's line is missing after a refusal or after no answer, reads the same for the two, is no alert, stands elsewhere than directly under the email's head or lacks "Try again"; with both failed one of the two lines or buttons is missing; "Try again" sends `mark_email_recorded` or the ledger's command as well, another payload, another key or nothing; its line stays once the day was recorded or goes while it was not; "Finish this email" sends a due day, or takes the due day's line away; or a button can be pressed while the other's request is on its way;
// no_claim=requests are stubbed. The line is held only while the page stays on the email: the test of a page that is left holds that.
test("a due day that was not recorded says so in a line of its own, and Try again sends it alone", async () => {
  const user = staff("manager");
  const thirds: [string, () => Response, string][] = [
    ["refused", () => refusal(409, "due_before_invoice"), DUE_NOT_RECORDED],
    ["no answer", noAnswer, DUE_NOT_KNOWN],
  ];
  const seconds: [string, (() => Response) | null][] = [
    ["carried out", null],
    ["refused", () => refusal(409, "no_bill")],
  ];
  for (const [third, failThird, words] of thirds) {
    for (const [second, failSecond] of seconds) {
      const where = `the second ${second}, the third ${third}`;
      const state = { billed: false, named: false };
      // What the third is answered, press by press: it fails, and then
      // is carried out.
      const dueAnswers = [failThird, () => executed(DUE_DAY_RESULT)];
      let marks = 0;
      const { calls } = stubFetch({
        [LIST]: () => json(200, page([NEW])),
        [detailOf(NEW)]: () => json(200, emailOf(state)),
        [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
        [RECORD]: () => {
          state.billed = true;
          return executed({ ...BILL_RESULT, bill_id: RESULT_BILL_ID });
        },
        [RECORDED]: () => {
          marks += 1;
          if (marks === 1 && failSecond !== null) {
            return failSecond();
          }
          state.named = true;
          return executed(RECORDED_RESULT);
        },
        [DUE_DAY]: () => (dueAnswers.shift() ?? noAnswer)(),
      });
      const view = await open(user, NEW);
      await openForm();
      await fill();
      typeDue(DUE_ON);
      await pressRecord();
      await waitFor(() => expect(dueLine(), where).not.toBeNull());

      // The due day's own line: an alert, directly under the email's
      // head, with its words and its button.
      const line = dueLine() as HTMLElement;
      expect(line.getAttribute("role"), where).toBe("alert");
      expect(pane().querySelector("dl.email-head")?.nextElementSibling).toBe(
        line,
      );
      expect(dueWords(), where).toBe(words);
      expect(tryAgain()?.parentElement, where).toBe(line);
      expect(tryAgain()?.disabled, where).toBe(false);
      expect(card(), where).toBeNull();
      expect(posts(calls), where).toEqual([
        RECORD_PATH,
        RECORDED_PATH,
        DUE_DAY_PATH,
      ]);
      if (failSecond === null) {
        // The email is finished, and the due day's line alone stands.
        expect(within(pane()).getByText("What a person did")).toBeTruthy();
        expect(paneAlerts(), where).toEqual([words]);
        expect(finishButton(), where).toBeNull();
      } else {
        // Both failed: both lines and both buttons stand.
        expect(paneAlerts(), where).toEqual([words, NOT_NAMED]);
        expect(finishButton()?.disabled, where).toBe(false);
        // "Finish this email" sends the second alone, and the due day's
        // line stays as it was.
        await userEvent.click(finishButton() as HTMLElement);
        await within(pane()).findByText("What a person did");
        expect(posts(calls), where).toEqual([
          RECORD_PATH,
          RECORDED_PATH,
          DUE_DAY_PATH,
          RECORDED_PATH,
        ]);
        expect(dueLine(), where).not.toBeNull();
        expect(dueWords(), where).toBe(words);
        expect(paneAlerts(), where).toEqual([words]);
        expect(tryAgain()?.disabled, where).toBe(false);
      }

      // "Try again" sends the third alone, with the same payload under
      // the same key, and its line goes when it is carried out.
      const sentBefore = posts(calls);
      await userEvent.click(tryAgain() as HTMLElement);
      await waitFor(() => expect(dueLine(), where).toBeNull());
      expect(posts(calls), where).toEqual([...sentBefore, DUE_DAY_PATH]);
      const given = await sentTo(calls, DUE_DAY_PATH);
      expect(given, where).toHaveLength(2);
      expect(given[1], where).toEqual(given[0]);
      expect(given[0]?.payload, where).toEqual({
        bill_id: RESULT_BILL_ID,
        due_date: DUE_ON,
      });
      expect(given[0]?.idempotency_key, where).toBe(
        dueDayKey(user, RESULT_BILL_ID, DUE_ON),
      );
      expect(tryAgain(), where).toBeNull();
      expect(paneAlerts(), where).toEqual([]);
      view.unmount();
      queryClient.clear();
    }
  }

  // Both failed, and the due day is tried first: its line goes, and what
  // the page says of the email, with its button, is as it was. A press
  // that is refused, and one with no answer, each leave the line with
  // its own words. While a request is on its way both buttons are
  // disabled.
  const state = { billed: false, named: false };
  let release: (response: Response) => void = () => {};
  let releaseMark: (response: Response) => void = () => {};
  const dueAnswers: (() => Response | Promise<Response>)[] = [
    () => refusal(409, "due_before_invoice"),
    noAnswer,
    () => refusal(403, "forbidden"),
    () =>
      new Promise<Response>((resolve) => {
        release = resolve;
      }),
  ];
  let marks = 0;
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () => json(200, emailOf(state)),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    [RECORD]: () => {
      state.billed = true;
      return executed({ ...BILL_RESULT, bill_id: RESULT_BILL_ID });
    },
    [RECORDED]: () => {
      marks += 1;
      if (marks === 1) {
        return refusal(409, "no_bill");
      }
      return new Promise<Response>((resolve) => {
        releaseMark = resolve;
      });
    },
    [DUE_DAY]: () => (dueAnswers.shift() ?? noAnswer)(),
  });
  await open(user, NEW);
  await openForm();
  await fill();
  typeDue(DUE_ON);
  await pressRecord();
  await waitFor(() => expect(dueLine()).not.toBeNull());
  expect(paneAlerts()).toEqual([DUE_NOT_RECORDED, NOT_NAMED]);

  // No answer: the line says that it is not known.
  await userEvent.click(tryAgain() as HTMLElement);
  await waitFor(() => expect(dueWords()).toBe(DUE_NOT_KNOWN));
  expect(paneAlerts()).toEqual([DUE_NOT_KNOWN, NOT_NAMED]);
  // Refused: the line says that the day was not recorded.
  await userEvent.click(tryAgain() as HTMLElement);
  await waitFor(() => expect(dueWords()).toBe(DUE_NOT_RECORDED));
  expect(paneAlerts()).toEqual([DUE_NOT_RECORDED, NOT_NAMED]);
  expect(posts(calls)).toEqual([
    RECORD_PATH,
    RECORDED_PATH,
    DUE_DAY_PATH,
    DUE_DAY_PATH,
    DUE_DAY_PATH,
  ]);
  // On its way: both buttons are disabled, and a press of either sends
  // nothing.
  await userEvent.click(tryAgain() as HTMLElement);
  await waitFor(() => expect(tryAgain()?.disabled).toBe(true));
  await waitFor(() => expect(finishButton()?.disabled).toBe(true));
  await userEvent.click(finishButton() as HTMLElement);
  await userEvent.click(tryAgain() as HTMLElement);
  expect(posts(calls).slice(5)).toEqual([DUE_DAY_PATH]);
  // Carried out: the line goes, and what stands of the email is as it
  // was, with its button to press again.
  release(executed(DUE_DAY_RESULT));
  await waitFor(() => expect(dueLine()).toBeNull());
  expect(paneAlerts()).toEqual([NOT_NAMED]);
  expect(offered()).toEqual(["Finish this email"]);
  await waitFor(() => expect(finishButton()?.disabled).toBe(false));
  const given = await sentTo(calls, DUE_DAY_PATH);
  expect(given).toHaveLength(4);
  expect(new Set(given.map((one) => one.idempotency_key)).size).toBe(1);
  expect(new Set(given.map((one) => JSON.stringify(one.payload))).size).toBe(1);
  expect(posts(calls).filter((path) => path === RECORDED_PATH)).toHaveLength(1);
  expect(posts(calls).filter((path) => path === RECORD_PATH)).toHaveLength(1);

  // And the other way about: while "Finish this email" is on its way the
  // due day's button, where one stands, would be disabled too. Here the
  // line is gone, and the press sends the second alone.
  await userEvent.click(finishButton() as HTMLElement);
  await waitFor(() => expect(finishButton()?.disabled).toBe(true));
  state.named = true;
  releaseMark(executed(RECORDED_RESULT));
  await within(pane()).findByText("What a person did");
  expect(posts(calls).slice(6)).toEqual([RECORDED_PATH]);
  queryClient.clear();
});

// protects=W1-36: while "Finish this email" is on its way the due day's "Try again" is disabled, as that one's button is while a due day is on its way, so that the two are sent one at a time;
// fails_when=with both lines standing, "Try again" can be pressed while `mark_email_recorded` is on its way, or sends a due day then;
// no_claim=requests are stubbed.
test("while Finish this email is on its way, Try again waits", async () => {
  const user = staff("manager");
  const state = { billed: false, named: false };
  let releaseMark: (response: Response) => void = () => {};
  let marks = 0;
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () => json(200, emailOf(state)),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    [RECORD]: () => {
      state.billed = true;
      return executed({ ...BILL_RESULT, bill_id: RESULT_BILL_ID });
    },
    [RECORDED]: () => {
      marks += 1;
      if (marks === 1) {
        return refusal(409, "no_bill");
      }
      return new Promise<Response>((resolve) => {
        releaseMark = resolve;
      });
    },
    [DUE_DAY]: () => refusal(409, "due_before_invoice"),
  });
  await open(user, NEW);
  await openForm();
  await fill();
  typeDue(DUE_ON);
  await pressRecord();
  await waitFor(() => expect(dueLine()).not.toBeNull());
  expect(paneAlerts()).toEqual([DUE_NOT_RECORDED, NOT_NAMED]);
  const sentBefore = posts(calls);

  await userEvent.click(finishButton() as HTMLElement);
  await waitFor(() => expect(tryAgain()?.disabled).toBe(true));
  expect(finishButton()?.disabled).toBe(true);
  await userEvent.click(tryAgain() as HTMLElement);
  expect(posts(calls)).toEqual([...sentBefore, RECORDED_PATH]);
  // Answered: the email is finished, and the due day's line stands as it
  // was, with its button to press again.
  state.named = true;
  releaseMark(executed(RECORDED_RESULT));
  await within(pane()).findByText("What a person did");
  expect(dueWords()).toBe(DUE_NOT_RECORDED);
  await waitFor(() => expect(tryAgain()?.disabled).toBe(false));
  expect(posts(calls)).toEqual([...sentBefore, RECORDED_PATH]);
  queryClient.clear();
});

// protects=W1-36 and Bills page rule 5: where the first command brings no answer the page asks the email again and sends nothing more until it has. Where the email then names no bill the form stays open with the day still in its field, and the next press sends it. Where it names one, no due day was sent: the due day's line stands with the words of a refusal, and "Try again" sends the third for the bill the email's reading names, its `unlinked_bill` or the bill of its handling;
// fails_when=after no answer a due day or `mark_email_recorded` is sent before a person presses anything; the form that stays open has lost the day; the form closes with no line of the due day, or with a line that has no "Try again"; "Try again" sends the day for another bill than the one the reading names, or sends another command with it; or the line stands where no day was typed;
// no_claim=requests are stubbed. The bill the reading names is the bill the person typed unless another person recorded one from the same email in that moment: the spec's known limits say so.
test("after no answer to the first command, the due day waits for the email's reading and goes to the bill it names", async () => {
  const user = staff("manager");
  const HANDLED_BILL: Bill = {
    ...BILL,
    id: "01960000-0000-7000-8000-0000000000b9",
  };
  // What the email holds when it is asked again, and the bill a due day
  // is then for.
  const then: [string, Detail, string | null][] = [
    ["a bill under its key", detail(NEW, { unlinked_bill: BILL }), BILL.id],
    [
      "what a person did",
      detail(email(1, "recorded_by_hand"), {
        handling: handled("recorded_by_hand", { bill: HANDLED_BILL }),
      }),
      HANDLED_BILL.id,
    ],
    ["neither", detail(NEW), null],
  ];
  for (const [holds, after, billId] of then) {
    let sent = 0;
    const { calls } = stubFetch({
      [LIST]: () => json(200, page([NEW])),
      [detailOf(NEW)]: () => json(200, sent > 0 ? after : detail(NEW)),
      [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
      [RECORD]: () => {
        sent += 1;
        return sent === 1
          ? noAnswer()
          : executed({ ...BILL_RESULT, bill_id: RESULT_BILL_ID });
      },
      [RECORDED]: () => executed(RECORDED_RESULT),
      [DUE_DAY]: () => executed(DUE_DAY_RESULT),
    });
    const view = await open(user, NEW);
    await openForm();
    await fill();
    typeDue(DUE_ON);
    await pressRecord();
    await screen.findByText(UNKNOWN);
    // Nothing was sent after the first command.
    expect(posts(calls), holds).toEqual([RECORD_PATH]);

    if (billId === null) {
      // The form stays open, with the day still in its field, and no
      // line of the due day stands in the pane.
      expect(card(), holds).not.toBeNull();
      expect(typed(), holds).toEqual({ ...FILLED, Due: DUE_ON });
      expect(dueLine(), holds).toBeNull();
      expect(tryAgain(), holds).toBeNull();
      // The next press sends the day, after the two.
      await pressRecord();
      await waitFor(() =>
        expect(posts(calls), holds).toEqual([
          RECORD_PATH,
          RECORD_PATH,
          RECORDED_PATH,
          DUE_DAY_PATH,
        ]),
      );
      expect(
        (await sentTo(calls, DUE_DAY_PATH)).map((one) => one.payload),
        holds,
      ).toEqual([{ bill_id: RESULT_BILL_ID, due_date: DUE_ON }]);
    } else {
      // The form is gone, and no due day was sent: its line stands with
      // the words of a refusal and its button, beside what the page says
      // of the first command.
      expect(card(), holds).toBeNull();
      expect(dueWords(), holds).toBe(DUE_NOT_RECORDED);
      expect(paneAlerts(), holds).toEqual([DUE_NOT_RECORDED, UNKNOWN]);
      expect(tryAgain()?.disabled, holds).toBe(false);
      // "Try again" sends the third alone, for the bill the email's
      // reading names.
      await userEvent.click(tryAgain() as HTMLElement);
      await waitFor(() => expect(dueLine(), holds).toBeNull());
      expect(posts(calls), holds).toEqual([RECORD_PATH, DUE_DAY_PATH]);
      const given = await sentTo(calls, DUE_DAY_PATH);
      expect(
        given.map((one) => one.payload),
        holds,
      ).toEqual([{ bill_id: billId, due_date: DUE_ON }]);
      expect(given[0]?.idempotency_key, holds).toBe(
        dueDayKey(user, billId, DUE_ON),
      );
      expect(paneAlerts(), holds).toEqual([UNKNOWN]);
    }
    view.unmount();
    queryClient.clear();
  }

  // With no day typed, no line of a due day stands, whatever the email
  // then names.
  let sent = false;
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () =>
      json(200, sent ? detail(NEW, { unlinked_bill: BILL }) : detail(NEW)),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    [RECORD]: () => {
      sent = true;
      return noAnswer();
    },
    [DUE_DAY]: () => executed(DUE_DAY_RESULT),
  });
  await open(user, NEW);
  await openForm();
  await fill();
  await pressRecord();
  await screen.findByText(UNKNOWN);
  expect(card()).toBeNull();
  expect(dueLine()).toBeNull();
  expect(tryAgain()).toBeNull();
  expect(paneAlerts()).toEqual([UNKNOWN]);
  expect(posts(calls)).toEqual([RECORD_PATH]);
  queryClient.clear();
});

// protects=W1-36: where the first command is refused since the email's key holds another call, the page knows that its own call was not carried out: a bill that then stands under the email's key is another call's, so the typed day is sent to no bill and no "Try again" is offered for one. Where the form closes the page says so in one line under the email's head, which stands while the page stays on that email; where the email names no bill the form stays open with the day in its field;
// fails_when=after `key_reuse_mismatch` a due day is sent, at once, by a button or by "Finish this email", also where the email asked again names a bill; the line "The due day was not sent. The bill for this email was recorded by another call." is missing where the form closes, is no alert, carries a button, or goes when "Finish this email" is pressed; "Try again" is offered; the form that stays open has lost the day; or the line stands where no day was typed or where the email names no bill;
// no_claim=requests are stubbed. What the key holds is not known to the page; the line says what the page does know, that its own call was not carried out.
test("after a key that holds another call no due day is sent, and the page says so where a bill then stands", async () => {
  const user = staff("manager");
  const then: [string, Detail, boolean][] = [
    ["a bill under its key", detail(NEW, { unlinked_bill: BILL }), true],
    [
      "what a person did",
      detail(email(1, "recorded_by_hand"), {
        handling: handled("recorded_by_hand"),
      }),
      true,
    ],
    ["neither", detail(NEW), false],
  ];
  for (const [holds, after, closes] of then) {
    let sent = false;
    const state = { named: false };
    const { calls } = stubFetch({
      [LIST]: () => json(200, page([NEW])),
      [detailOf(NEW)]: () =>
        json(
          200,
          state.named
            ? detail(email(1, "recorded_by_hand"), {
                handling: handled("recorded_by_hand"),
              })
            : sent
              ? after
              : detail(NEW),
        ),
      [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
      [RECORD]: () => {
        sent = true;
        return refusal(409, "key_reuse_mismatch");
      },
      [RECORDED]: () => {
        state.named = true;
        return executed(RECORDED_RESULT);
      },
      [DUE_DAY]: () => executed(DUE_DAY_RESULT),
    });
    const view = await open(user, NEW);
    await openForm();
    await fill();
    typeDue(DUE_ON);
    await pressRecord();
    await screen.findByText(KEY_HELD);
    expect(posts(calls), holds).toEqual([RECORD_PATH]);
    expect(tryAgain(), holds).toBeNull();

    if (!closes) {
      // The form stays open with the day in its field, and no line of
      // the due day stands.
      expect(card(), holds).not.toBeNull();
      expect(typed(), holds).toEqual({ ...FILLED, Due: DUE_ON });
      expect(dueLine(), holds).toBeNull();
    } else {
      // The form is gone. One line under the email's head says that the
      // day was not sent, with no button.
      expect(card(), holds).toBeNull();
      const line = dueLine() as HTMLElement;
      expect(line.textContent, holds).toBe(DUE_NOT_SENT);
      expect(line.getAttribute("role"), holds).toBe("alert");
      expect(line.querySelector("button"), holds).toBeNull();
      expect(pane().querySelector("dl.email-head")?.nextElementSibling).toBe(
        line,
      );
      expect(paneAlerts(), holds).toEqual([DUE_NOT_SENT, KEY_HELD]);
      if (holds === "a bill under its key") {
        // "Finish this email" sends the second command alone, and no due
        // day; the line stands while the page stays on that email.
        await userEvent.click(finishButton() as HTMLElement);
        await within(pane()).findByText("What a person did");
        expect(posts(calls), holds).toEqual([RECORD_PATH, RECORDED_PATH]);
        expect(dueLine()?.textContent, holds).toBe(DUE_NOT_SENT);
        expect(paneAlerts(), holds).toEqual([DUE_NOT_SENT]);
        expect(tryAgain(), holds).toBeNull();
      }
    }
    // Nothing sent a due day.
    expect(posts(calls).includes(DUE_DAY_PATH), holds).toBe(false);
    view.unmount();
    queryClient.clear();
  }

  // With no day typed nothing is said of a due day.
  let sent = false;
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () =>
      json(200, sent ? detail(NEW, { unlinked_bill: BILL }) : detail(NEW)),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    [RECORD]: () => {
      sent = true;
      return refusal(409, "key_reuse_mismatch");
    },
  });
  await open(user, NEW);
  await openForm();
  await fill();
  await pressRecord();
  await screen.findByText(KEY_HELD);
  expect(dueLine()).toBeNull();
  expect(paneAlerts()).toEqual([KEY_HELD]);
  expect(posts(calls)).toEqual([RECORD_PATH]);
  queryClient.clear();
});

// protects=W1-36 and Bills page rule 1: the typed day is held only while the page stays on its email, in no address and in no storage. With the page drawn again on that email after a second and a third command that were both refused, "Finish this email" stands and no line of the due day does: that button sends its one command, and nothing sends a due day;
// fails_when=a page drawn again on the email shows a line of the due day or "Try again", "Finish this email" is missing, a press of it sends a due day or the ledger's command, the day is kept in the address, in `localStorage` or in `sessionStorage`, or the line follows the page to another email;
// no_claim=requests are stubbed, and the page is drawn again in the same test: the bill then has the default terms, which the Bills page's own test reads as "Net 30, the default".
test("a page that is left keeps no due day: Finish this email sends its one command", async () => {
  const user = staff("manager");
  const state = { billed: false, named: false };
  const routes = (): Parameters<typeof stubFetch>[0] => ({
    [LIST]: () => json(200, page([NEW, HANDED])),
    [detailOf(NEW)]: () => json(200, emailOf(state)),
    [detailOf(HANDED)]: () => json(200, detail(HANDED)),
    [`GET ${OPTIONS_PATH}`]: () => json(200, OPTIONS),
    [RECORD]: () => {
      state.billed = true;
      return executed({ ...BILL_RESULT, bill_id: RESULT_BILL_ID });
    },
    [RECORDED]: () => refusal(409, "no_bill"),
    [DUE_DAY]: () => refusal(409, "due_before_invoice"),
  });
  const first = stubFetch(routes());
  const view = await open(user, NEW);
  await openForm();
  await fill();
  typeDue(DUE_ON);
  await pressRecord();
  await waitFor(() => expect(dueLine()).not.toBeNull());
  // Both were refused: both lines and both buttons stand.
  expect(paneAlerts()).toEqual([DUE_NOT_RECORDED, NOT_NAMED]);
  expect(posts(first.calls)).toEqual([
    RECORD_PATH,
    RECORDED_PATH,
    DUE_DAY_PATH,
  ]);
  // The day is in no address and in no storage.
  expect(screen.getByTestId("address").textContent).toBe(
    `/invoices/${NEW.id}?status=all`,
  );
  for (const storage of [localStorage, sessionStorage]) {
    for (let at = 0; at < storage.length; at += 1) {
      const key = storage.key(at) ?? "";
      expect(`${key}${storage.getItem(key)}`).not.toContain(DUE_ON);
    }
  }

  // Another email of the list is opened, in the same page: the line
  // does not follow, and coming back does not bring it back.
  await userEvent.click(
    within(document.querySelector(".inbox-list") as HTMLElement).getByRole(
      "link",
      { name: HANDED.subject },
    ),
  );
  await screen.findByRole("heading", { name: HANDED.subject });
  expect(dueLine()).toBeNull();
  expect(tryAgain()).toBeNull();
  await userEvent.click(
    within(document.querySelector(".inbox-list") as HTMLElement).getByRole(
      "link",
      { name: NEW.subject },
    ),
  );
  await screen.findByRole("heading", { name: NEW.subject });
  await waitFor(() => expect(finishButton()).not.toBeNull());
  expect(dueLine()).toBeNull();
  expect(tryAgain()).toBeNull();
  view.unmount();
  queryClient.clear();

  // The page is drawn again on that email: "Finish this email" stands,
  // and no line of the due day does.
  const again = stubFetch({
    ...routes(),
    [RECORDED]: () => {
      state.named = true;
      return executed(RECORDED_RESULT);
    },
  });
  await open(user, NEW);
  await waitFor(() => expect(offered()).toEqual(["Finish this email"]));
  expect(dueLine()).toBeNull();
  expect(tryAgain()).toBeNull();
  expect(paneAlerts()).toEqual([]);
  // One press, one command: the second, and nothing sends a due day.
  await userEvent.click(finishButton() as HTMLElement);
  await within(pane()).findByText("What a person did");
  expect(posts(again.calls)).toEqual([RECORDED_PATH]);
  expect(dueLine()).toBeNull();
  expect(tryAgain()).toBeNull();
  queryClient.clear();
});

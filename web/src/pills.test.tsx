// The classes the look hangs on (docs/specs/d1-look-of-the-screens.md):
// a state is a pill of the colour the spec's table gives it, only where an
// element holds the state and nothing else; the owner's header is a bar
// across the top; sign-in has the mark above its heading. The colours
// themselves are the style sheet's, and styles.test.ts reads them.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { Route, Routes } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "./api/client";
import type { components } from "./api/schema";
import { Associations } from "./pages/Associations";
import { AuditLog } from "./pages/AuditLog";
import { Bank } from "./pages/Bank";
import { Bills } from "./pages/Bills";
import { BoardPackets } from "./pages/BoardPackets";
import { CloseDesk } from "./pages/CloseDesk";
import { Documents } from "./pages/Documents";
import { InvoiceInbox } from "./pages/InvoiceInbox";
import { Owners } from "./pages/Owners";
import { Questionnaires } from "./pages/Questionnaires";
import { SignIn } from "./pages/SignIn";
import { Statements } from "./pages/Statements";
import { TrialBalance } from "./pages/TrialBalance";
import { Vendor } from "./pages/Vendor";
import { Vendors } from "./pages/Vendors";
import { Work } from "./pages/Work";
import { Root } from "./Root";
import { SESSION_KEY } from "./session";
import { ADMIN, json, noContent, renderAt, stubFetch } from "./test/helpers";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file,
// so that a mark of what is overdue hangs on no day the tests run on.
vi.mock("./times", async (original) => ({
  ...(await original<typeof import("./times")>()),
  readersDay: () => "2026-12-15",
}));

type Period = components["schemas"]["PeriodOut"];
type Bill = components["schemas"]["BillOut"];
type Email = components["schemas"]["InvoiceEmailOut"];
type Portal = components["schemas"]["OwnerOut"]["portal"];

const ID = "01960000-0000-7000-8000-0000000000a1";
const UNDER = `/api/associations/${ID}`;
const ASSOCIATION = { id: ID, name: "Abbott Townhomes" };

beforeEach(() => {
  window.localStorage.clear();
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

/** A page of an association, alone, as a signed-in admin sees it. */
function renderPage(page: string, element: ReactNode, search = "") {
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  return renderAt(
    `/associations/${ID}/${page}${search}`,
    <Routes>
      <Route path={`/associations/:associationId/${page}`} element={element} />
    </Routes>,
  );
}

/**
 * The classes of the pill a cell holds: the cell's one element, which must
 * hold the cell's whole text, so that the state stands alone in it.
 */
function pillIn(cell: Element | null | undefined): string {
  expect(cell?.children).toHaveLength(1);
  const pill = cell?.firstElementChild;
  expect(pill?.tagName).toBe("SPAN");
  expect(pill?.textContent).toBe(cell?.textContent);
  return pill?.className ?? "";
}

/** The cell of a row of the page's table that holds `text`, at `column`. */
function cellOf(text: string, column: number): Element | undefined {
  const row = screen.getByText(text).closest("tr");
  return row?.querySelectorAll("td")[column];
}

// protects=a bill's status is a pill of the spec's colour: To approve and To pay amber, since a person must act, and Paid green;
// fails_when=a status is plain text, has another colour, or shares its pill with other text;
// no_claim=requests are stubbed; the colours are the style sheet's.
test("a bill's status is a pill: To approve and To pay amber, Paid green", async () => {
  const bill = (number: number, status: Bill["status"]): Bill => ({
    id: `01960000-0000-7000-8000-0000000000b${number}`,
    vendor: {
      id: "01960000-0000-7000-8000-0000000000c1",
      name: "Evergreen",
      standing: null,
    },
    invoice_number: `LS-00${number}`,
    invoice_date: "2025-01-20",
    due_date: "2025-02-19",
    due_stored: false,
    description: "January mowing",
    amount_cents: 1250000,
    account: { code: "6100", name: "Landscaping" },
    fund: "operating",
    status,
    approval: null,
    payment: null,
  });
  stubFetch({
    [`GET ${UNDER}/bills`]: () =>
      json(200, {
        items: [bill(1, "open"), bill(2, "approved"), bill(3, "paid")],
        next_cursor: null,
      }),
    [`GET ${UNDER}/bills/summary`]: () =>
      json(200, {
        open: { count: 1, amount_cents: 1250000 },
        approved: { count: 1, amount_cents: 1250000 },
        waiting: { count: 2, amount_cents: 2500000 },
        overdue: { count: 2, amount_cents: 2500000 },
      }),
  });
  renderPage("bills", <Bills />);
  await screen.findByText("LS-003");

  // The status is the ninth cell of an admin's row: a tick, the invoice
  // date, the vendor, the invoice number, the description, the account,
  // the fund and the amount stand before it.
  expect(pillIn(cellOf("LS-001", 8))).toBe("pill amber");
  expect(cellOf("LS-001", 8)?.textContent).toBe("To approve");
  expect(pillIn(cellOf("LS-002", 8))).toBe("pill amber");
  expect(cellOf("LS-002", 8)?.textContent).toBe("To pay");
  expect(pillIn(cellOf("LS-003", 8))).toBe("pill green");
  expect(cellOf("LS-003", 8)?.textContent).toBe("Paid");
});

// protects=U2-21 and the look's table of pills: what a row of the bills offers is a button and not a pill, and the sentence that tells a person why they are offered none is a sentence and not a pill;
// fails_when=Approve or Pay is drawn with a pill's class or is no button, the sentence "You approved it, so another person pays." is drawn as a pill, or the status beside either is no longer one;
// no_claim=requests are stubbed; that the button stands on the surface and not on a tint is the style sheet's, which styles.test.ts reads.
test("a row's button is a button, and the approver's sentence is no pill", async () => {
  const bill = (number: number, status: Bill["status"]): Bill => ({
    id: `01960000-0000-7000-8000-0000000000b${number}`,
    vendor: {
      id: "01960000-0000-7000-8000-0000000000c1",
      name: "Evergreen",
      standing: null,
    },
    invoice_number: `LS-00${number}`,
    invoice_date: "2025-01-20",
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
            // The second bill was approved by the admin who is signed in,
            // the third by another staff member.
            by:
              number === 2
                ? { type: "staff", id: ADMIN.id, email: ADMIN.email }
                : {
                    type: "staff",
                    id: "01960000-0000-7000-8000-000000000002",
                    email: "manager@alder.example.com",
                  },
          },
    payment: null,
  });
  const bills = [bill(1, "open"), bill(2, "approved"), bill(3, "approved")];
  stubFetch({
    [`GET ${UNDER}/bills`]: () =>
      json(200, { items: bills, next_cursor: null }),
    [`GET ${UNDER}/bills/summary`]: () =>
      json(200, {
        open: { count: 1, amount_cents: 1250000 },
        approved: { count: 2, amount_cents: 2500000 },
        waiting: { count: 3, amount_cents: 3750000 },
        overdue: { count: 3, amount_cents: 3750000 },
      }),
  });
  renderPage("bills", <Bills />);
  await screen.findByText("LS-003");

  // Approve and Pay: each the one element of its cell, a button of the
  // class the style sheet gives a row's acting button, and no pill.
  for (const [number, name] of [
    ["LS-001", "Approve"],
    ["LS-003", "Pay"],
  ] as const) {
    const cell = cellOf(number, 9);
    expect(cell?.children).toHaveLength(1);
    const button = cell?.firstElementChild;
    expect(button?.tagName).toBe("BUTTON");
    expect(button?.textContent).toBe(name);
    expect(button?.className).toBe("primary");
    // The status beside it is still a pill.
    expect(pillIn(cellOf(number, 8))).toBe("pill amber");
  }
  // The bill this person approved: the sentence, which is no pill, and no
  // button.
  const cell = cellOf("LS-002", 9);
  expect(cell?.textContent).toBe("You approved it, so another person pays.");
  expect(cell?.querySelector("button")).toBeNull();
  expect(cell?.querySelector(".pill")).toBeNull();
  expect(cell?.firstElementChild?.className).toBe("approver-note");
  expect(pillIn(cellOf("LS-002", 8))).toBe("pill amber");
});

// protects=an invoice email's status is a pill of the spec's colour in the list and beside it, and a state inside a sentence is not;
// fails_when=New is not blue, To decide or Needs a person not amber, Approved not green, Rejected not the quiet one, Recorded by hand not green, Set aside not the quiet one, or the sentence that begins "Needs a person:" is drawn as a pill;
// no_claim=requests are stubbed; the colours are the style sheet's. An email in each of its seven states, the two a person finished each with what the person did in its answer.
test("an invoice email's status is a pill, in the list and beside it", async () => {
  const email = (number: number, status: Email["status"]): Email => ({
    id: `01960000-0000-7000-8000-0000000000e${number}`,
    received_date: "2025-03-10",
    from_address: "billing@example.com",
    subject: `Invoice ${number}`,
    status,
    association: null,
    vendor: null,
    amount_cents: null,
    to_check: false,
    reason: null,
    possible_duplicates: [],
  });
  const emails = [
    email(1, "new"),
    email(2, "proposed"),
    email(3, "needs_person"),
    email(4, "approved"),
    email(5, "rejected"),
    email(6, "recorded_by_hand"),
    email(7, "set_aside"),
  ];
  // What a person did with the two finished ones, as their reading sends
  // it: a bill recorded by hand, and a setting aside with its reason.
  const handled = (item: Email) => {
    const person = {
      reason: null,
      note: null,
      by: "manager1@example.com",
      at: "2026-11-27T12:00:00.000000Z",
      bill: null,
    };
    if (item.status === "recorded_by_hand") {
      return {
        ...person,
        kind: "recorded_by_hand",
        bill: {
          id: "01960000-0000-7000-8000-0000000000b6",
          association: ASSOCIATION,
          vendor: {
            id: "01960000-0000-7000-8000-0000000000c1",
            name: "Greenway Lawn Care",
          },
          account: { code: "6100", name: "Landscaping" },
          fund: { code: "operating", name: "Operating fund" },
          invoice_number: "GW-6",
          invoice_date: "2025-03-10",
          amount_cents: 125000,
          description: "Mowing",
        },
      };
    }
    return item.status === "set_aside"
      ? { ...person, kind: "set_aside", reason: "duplicate" }
      : null;
  };
  const coded = (item: Email) =>
    item.status === "needs_person"
      ? {
          outcome: "needs_person",
          reason: "no association is named",
          model: "stand-in",
          coded_at: "2026-11-26T12:00:00.000000Z",
          proposal: null,
        }
      : null;
  stubFetch({
    "GET /api/invoice-emails": () =>
      json(200, { items: emails, next_cursor: null }),
    ...Object.fromEntries(
      emails.map((item) => [
        `GET /api/invoice-emails/${item.id}`,
        () =>
          json(200, {
            // An opened email holds its row's names but its possible
            // duplicates, which it sends with the bill each led to.
            ...item,
            possible_duplicates: undefined,
            body: "Hello",
            coding: coded(item),
            bill_key: `invoice-inbox:bill:${item.id}`,
            handling: handled(item),
            unlinked_bill: null,
            duplicate_details: [],
            to_check: false,
            check_state: null,
            check: null,
            mistake: null,
            can_report_mistake: false,
            books_differ: null,
          }),
      ]),
    ),
  });
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  // Both of the page's routes, with every email asked for: the answer
  // holds one of each state.
  renderAt(
    "/invoices?status=all",
    <Routes>
      <Route path="/invoices" element={<InvoiceInbox />} />
      <Route path="/invoices/:emailId" element={<InvoiceInbox />} />
    </Routes>,
  );
  await screen.findByText("Invoice 5");

  const expected: [string, string, string][] = [
    ["Invoice 1", "New", "pill blue"],
    ["Invoice 2", "To decide", "pill amber"],
    ["Invoice 3", "Needs a person", "pill amber"],
    ["Invoice 4", "Approved", "pill green"],
    ["Invoice 5", "Rejected", "pill grey"],
    ["Invoice 6", "Recorded by hand", "pill green"],
    ["Invoice 7", "Set aside", "pill grey"],
  ];
  for (const [subject, text, classes] of expected) {
    const cell = cellOf(subject, 6);
    expect(cell?.textContent).toBe(text);
    expect(pillIn(cell), text).toBe(classes);
  }

  // Beside the list the status is in a `dd` of its own, which is the pill:
  // nothing is put around it, and the name before it holds no text of ours.
  // The pane stands once an email is open: the first is opened, and the
  // pane is then found.
  await userEvent.click(screen.getByRole("link", { name: "Invoice 1" }));
  await screen.findByRole("heading", { name: "Invoice 1" });
  const pane = document.querySelector(".inbox-detail") as HTMLElement;
  for (const [subject, text, classes] of expected) {
    await userEvent.click(screen.getByRole("link", { name: subject }));
    await within(pane).findByRole("heading", { name: subject });
    const status = within(pane).getByText("Status").nextElementSibling;
    expect(status?.tagName).toBe("DD");
    expect(status?.textContent).toBe(text);
    expect(status?.children).toHaveLength(0);
    expect(status?.className, text).toBe(classes);
  }

  // A state inside a sentence gets no pill.
  await userEvent.click(screen.getByRole("link", { name: "Invoice 3" }));
  const sentence = await within(pane).findByText(
    "Needs a person: no association is named",
  );
  expect(sentence.className).toBe("needs-person");
  expect(sentence.children).toHaveLength(0);
  // The agent's coding and the email's head keep their lists: the tick is
  // the style sheet's, and no text is put in a `dt`.
  expect(pane.querySelector("dl.email-head")).not.toBeNull();
  for (const term of pane.querySelectorAll("dt")) {
    expect(term.children).toHaveLength(0);
  }
});

const TRIAL_BALANCE = (closed: boolean) => ({
  association: ASSOCIATION,
  period: period(closed ? "2025-02" : "2025-03", closed),
  funds: [],
  closing_debit_cents: 0,
  closing_credit_cents: 0,
});

// protects=the state of a month is a pill, green when closed and blue when open, on the element that already held it, and "In balance" is green by the style sheet with no class added;
// fails_when=the month's state has another colour, is wrapped in another element, or `p.in-balance` is given a class;
// no_claim=requests are stubbed; one page, the trial balance: the bank and the statements pages are in the tests after this.
test("the state of a month is a pill, and In balance has no class added", async () => {
  stubFetch({
    [`GET ${UNDER}/periods`]: () =>
      json(200, { items: [period("2025-02", true), period("2025-03", false)] }),
    [`GET ${UNDER}/trial-balance`]: (request) =>
      json(
        200,
        TRIAL_BALANCE(
          new URL(request.url).searchParams.get("period") === "2025-02",
        ),
      ),
  });
  renderPage("trial-balance", <TrialBalance />);

  const closed = await screen.findByText("Closed");
  expect(closed.className).toBe("period-status pill green");
  expect(closed.children).toHaveLength(0);
  expect(closed.parentElement?.className).toBe("filters");
  expect(screen.getByText("In balance").className).toBe("in-balance");
  expect(screen.getByText("In balance").tagName).toBe("P");

  await userEvent.selectOptions(screen.getByLabelText("Month"), "2025-03");
  const open = await screen.findByText("Open");
  expect(open.className).toBe("period-status pill blue");
  expect(open.parentElement?.className).toBe("filters");
});

/** What the reconciliation endpoint answers, in one of its three states. */
function reconciliation(state: "reconciled" | "stale" | "none") {
  return {
    association: ASSOCIATION,
    bank_account: {
      id: "01960000-0000-7000-8000-0000000000d1",
      name: "Operating account",
    },
    period: period("2025-02", true),
    statement: {
      opening_balance_cents: 100,
      closing_balance_cents: 100,
      lines: [],
    },
    ledger_balance_cents: 100,
    deposits_in_transit: { total_cents: 0, items: [] },
    outstanding_payments: { total_cents: 0, items: [] },
    difference_cents: 0,
    reconciliation:
      state === "none"
        ? null
        : {
            reconciled_at: "2026-12-01T17:03:11.482913Z",
            by: { type: "system", id: null, email: null },
            current: state === "reconciled",
          },
    // Who checked (docs/specs/r1-who-checked-and-what-was-sent.md): the
    // system made the reconciliation, and nobody has reviewed it. Null
    // where the statement has no reconciliation.
    review:
      state === "none"
        ? null
        : {
            reconciliation_id: "01960000-0000-7000-8000-0000000000d2",
            reconciled_by: { type: "system", id: null, label: null },
            reviewed_at: null,
            reviewed_by: null,
            reviewer_payments: null,
          },
  };
}

// protects=a bank account's state is a pill: Reconciled green, Not reconciled and Needs reconciling again amber, and the month's state beside the fields as on the trial balance;
// fails_when=a state has another colour or none, or the day of the reconciliation is drawn inside the pill;
// no_claim=requests are stubbed; the colours are the style sheet's.
test.each([
  ["reconciled", "Reconciled", "pill green", "SPAN"],
  ["stale", "Needs reconciling again", "reconciliation-state pill amber", "P"],
  ["none", "Not reconciled", "reconciliation-state pill amber", "P"],
] as const)(
  "a bank account that is %s shows %s as a pill",
  async (state, text, classes, tag) => {
    stubFetch({
      [`GET ${UNDER}/bank-accounts`]: () =>
        json(200, {
          items: [
            {
              id: "01960000-0000-7000-8000-0000000000d1",
              name: "Operating account",
              account: { code: "1000", name: "Operating cash" },
              fund: { code: "operating", name: "Operating fund" },
              opened_on: "2025-01-01",
            },
          ],
        }),
      [`GET ${UNDER}/periods`]: () =>
        json(200, { items: [period("2025-02", true)] }),
      "GET /api/bank-accounts/01960000-0000-7000-8000-0000000000d1/reconciliation":
        () => json(200, reconciliation(state)),
    });
    renderPage("bank", <Bank />);

    const shown = await screen.findByText(text);
    expect(shown.tagName).toBe(tag);
    expect(shown.className).toBe(classes);
    expect(shown.children).toHaveLength(0);
    expect(screen.getByText("Closed").className).toBe(
      "period-status pill green",
    );
    expect(screen.getByText("In balance").className).toBe("in-balance");
    if (state === "reconciled") {
      // The day stands beside the pill, not in it.
      expect(shown.parentElement?.className).toBe("reconciliation-state");
      expect(screen.getByText("on Dec 1, 2026").className).toBe(
        "reconciled-on",
      );
    }
  },
);

// protects=on the statements page the month's state is a pill on the element that stands beside the month's field, and the statement is drawn inside one element that names its kind;
// fails_when=the state is wrapped or moved, or the statement is not inside `div.statement-view`;
// no_claim=requests are stubbed; one statement, the owners' balances by age.
test("the statements page marks the month's state and wraps the statement", async () => {
  stubFetch({
    [`GET ${UNDER}/periods`]: () =>
      json(200, { items: [period("2025-02", true)] }),
    [`GET ${UNDER}/receivables-aging`]: () =>
      json(200, {
        association: ASSOCIATION,
        period: period("2025-02", true),
        units_owing: 0,
        units_in_credit: 0,
        items: [],
        totals: {
          days_0_30_cents: 0,
          days_31_60_cents: 0,
          days_61_90_cents: 0,
          days_over_90_cents: 0,
          owed_cents: 0,
          prepaid_cents: 0,
        },
        receivable_account_cents: 0,
        prepaid_account_cents: 0,
      }),
  });
  renderPage("statements", <Statements />, "?view=receivables");

  const verdict = await screen.findByText("Agrees with the books");
  expect(verdict.className).toBe("in-balance");
  expect(verdict.parentElement?.className).toBe(
    "statement-view statement-receivables",
  );
  expect(verdict.parentElement?.tagName).toBe("DIV");
  const state = screen.getByText("Closed");
  expect(state.className).toBe("period-status pill green");
  expect(state.parentElement?.className).toBe("filters");
});

// protects=an owner's access is a pill where it is a state: Active green, Disabled and No login the quiet one; the sentence that begins "Invited" is not a pill;
// fails_when=a state has another colour, or the sentence is drawn as a pill;
// no_claim=requests are stubbed; the colours are the style sheet's.
test("an owner's access is a pill, but for the sentence that begins Invited", async () => {
  const owner = (number: number, portal: Portal) => ({
    unit: {
      id: `01960000-0000-7000-8000-0000000000b${number}`,
      label: `10${number}`,
    },
    person: {
      id: `01960000-0000-7000-8000-0000000000c${number}`,
      full_name: `Owner Number ${number}`,
      email: `owner${number}@example.com`,
    },
    portal,
    invite:
      portal === "invited"
        ? {
            id: "01960000-0000-7000-8000-0000000000f1",
            kind: "new",
            expires_at: "2026-12-03T10:00:00.000000Z",
          }
        : null,
    last_invite_id: null,
    access_changed_at: null,
  });
  stubFetch({
    [`GET ${UNDER}/owners`]: () =>
      json(200, {
        items: [
          owner(1, "none"),
          owner(2, "invited"),
          owner(3, "active"),
          owner(4, "disabled"),
        ],
        next_cursor: null,
      }),
  });
  renderPage("owners", <Owners />);
  await screen.findByText("Owner Number 4");

  expect(pillIn(cellOf("Owner Number 1", 3))).toBe("pill grey");
  expect(cellOf("Owner Number 1", 3)?.textContent).toBe("No login");
  expect(pillIn(cellOf("Owner Number 3", 3))).toBe("pill green");
  expect(cellOf("Owner Number 3", 3)?.textContent).toBe("Active");
  expect(pillIn(cellOf("Owner Number 4", 3))).toBe("pill grey");
  expect(cellOf("Owner Number 4", 3)?.textContent).toBe("Disabled");
  // A sentence: text alone in its cell, and no pill.
  const invited = cellOf("Owner Number 2", 3);
  expect(invited?.textContent).toBe("Invited, link expires Dec 3, 2026");
  expect(invited?.children).toHaveLength(0);
});

// protects=the kind of an association is a quiet pill whose text is the kind as the server sends it, and an audit entry's outcome and a replaced section's mark are quiet pills;
// fails_when=the kind's text is changed, for one in upper case among them, or one of the three is plain text;
// no_claim=requests are stubbed; upper case is the style sheet's, which styles.test.ts reads.
test("the kind of an association, an outcome and a replaced mark are quiet pills", async () => {
  stubFetch({
    "GET /api/work/associations": () =>
      json(200, {
        items: [
          {
            ...ASSOCIATION,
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
  });
  const list = renderAt("/associations", <Associations />);
  await screen.findByText("Abbott Townhomes");
  const kind = cellOf("Abbott Townhomes", 1);
  expect(pillIn(kind)).toBe("pill grey kind");
  expect(kind?.textContent).toBe("townhome");
  // The row's one link to a page is the name, which stays a link and is no
  // pill.
  const name = cellOf("Abbott Townhomes", 0);
  expect(name?.textContent).toBe("Abbott Townhomes");
  expect(name?.querySelector("a")?.textContent).toBe("Abbott Townhomes");
  expect(name?.querySelector(".pill")).toBeNull();
  list.unmount();
  queryClient.clear();

  stubFetch({
    "GET /api/audit": () =>
      json(200, {
        items: [
          {
            id: "01960000-0000-7000-8000-0000000000d1",
            occurred_at: "2026-12-01T17:03:11.482913Z",
            actor_label: "admin@alder.example.com",
            command_name: "create_unit",
            outcome: "executed",
            association_name: "Abbott Townhomes",
            thing: null,
          },
        ],
        next_cursor: null,
      }),
    // The commands the log holds, for the page's filter.
    "GET /api/audit/commands": () => json(200, { items: ["create_unit"] }),
    // The actors the log holds, for the filter Actor: here none is sent.
    "GET /api/audit/actors": () => json(200, { items: [] }),
  });
  const audit = renderAt("/audit", <AuditLog />);
  // The command's name is in the page's select as well: the row is found
  // by who acted.
  await screen.findByText("admin@alder.example.com");
  expect(pillIn(cellOf("admin@alder.example.com", 4))).toBe("pill grey");
  expect(cellOf("admin@alder.example.com", 4)?.textContent).toBe("Done");
  audit.unmount();
  queryClient.clear();

  const documentId = "01960000-0000-7000-8000-0000000000e1";
  stubFetch({
    [`GET ${UNDER}/documents`]: () =>
      json(200, { association: ASSOCIATION, items: [] }),
    [`GET ${UNDER}/document-search`]: () =>
      json(200, {
        items: [
          {
            document_id: documentId,
            title: "Declaration",
            kind: "declaration",
            number: "4.3",
            heading: "Late Fees",
            replaced: true,
            snippet: "a [[late]] fee",
          },
        ],
      }),
  });
  renderPage("documents", <Documents />, "?q=late");
  const mark = await screen.findByText("Replaced");
  expect(mark.className).toBe("replaced pill grey");
  expect(mark.children).toHaveLength(0);
});

// protects=the owner's header is the app's header drawn as a bar across the top, with the company's name, the owner's name and Sign out as before, and the balance is one sentence in one element;
// fails_when=the header loses a class or gains a mark, a word or a link, its three parts change or move, or the balance is split or given another class;
// no_claim=requests are stubbed; that the bar is drawn across the top is the style sheet's, judged from the photographs.
test("the owner's header is a bar across the top, with what it held before", async () => {
  vi.stubGlobal("location", {
    pathname: "/portal",
    assign: vi.fn(),
    origin: "https://homes.example.com",
  });
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/portal/me": () =>
      json(200, {
        person: {
          id: "01960000-0000-7000-8000-0000000000c1",
          full_name: "Casey Morgan",
        },
        email: "casey@example.com",
        company: {
          id: "01960000-0000-7000-8000-00000000000a",
          name: "Alder Management",
        },
      }),
    "GET /api/portal/units": () =>
      json(200, {
        as_of: "2025-02-28",
        items: [
          {
            unit: {
              id: "01960000-0000-7000-8000-0000000000b1",
              label: "101",
              street: "101 Alder Way",
              city: "Springfield",
              postal_code: "00000",
            },
            association: { id: ID, name: "Alder Association 1" },
            owned_since: "2025-01-01",
            has_ledger: true,
            balance_cents: 34700,
            brought_forward_cents: 0,
          },
        ],
      }),
    "GET /api/portal/units/01960000-0000-7000-8000-0000000000b1/activity": () =>
      json(200, { items: [], next_cursor: null }),
  });
  const { container } = renderAt("/portal", <Root />);
  await screen.findByText("Nothing yet.");
  const balance = container.querySelector(".portal-balance") as HTMLElement;

  const headers = container.querySelectorAll("header");
  expect(headers).toHaveLength(1);
  const header = headers[0] as HTMLElement;
  expect(header.className).toBe("app-header top");
  expect(
    Array.from(header.children).map((child) => [
      child.tagName,
      child.className,
      child.textContent,
    ]),
  ).toEqual([
    ["SPAN", "brand", "Alder Management"],
    ["SPAN", "who", "Casey Morgan"],
    ["BUTTON", "", "Sign out"],
  ]);
  // No mark, no icon, no navigation: the bar is the owner's company's.
  expect(header.querySelector("svg, nav, a")).toBeNull();
  expect(screen.queryByRole("navigation")).toBeNull();
  // `main` follows the header, and is not inside the staff's shell.
  expect(header.nextElementSibling).toBe(screen.getByRole("main"));
  expect(container.querySelector(".shell")).toBeNull();

  // The sentence of the balance: whole, in one element, set in three parts.
  expect(balance.textContent).toBe("You owe $347.00 as of Feb 28, 2025.");
  expect(balance.className).toBe("portal-balance");
  expect(balance.tagName).toBe("P");
  expect(
    Array.from(balance.children).map((part) => [
      part.tagName,
      part.textContent,
    ]),
  ).toEqual([
    ["SPAN", "You owe "],
    ["STRONG", "$347.00"],
    ["SPAN", "as of Feb 28, 2025."],
  ]);
  // The activity is a table in a card.
  const table = screen.getByRole("table");
  expect(table.parentElement?.className).toBe("table-card");
});

// protects=the staff's sign-in has the mark above its heading and no word added, and the mark is decoration;
// fails_when=the mark is missing, stands elsewhere, holds text or is not hidden, or the page says another word;
// no_claim=the page is drawn alone; that it is one card in the middle of the page is the style sheet's.
test("the staff's sign-in has the mark above its heading, and no word added", () => {
  const { container } = renderAt("/signin", <SignIn onSignedIn={vi.fn()} />);
  const main = screen.getByRole("main");
  expect(container.firstElementChild).toBe(main);
  expect(main.className).toBe("signin");
  const [mark, heading, form, ...more] = Array.from(main.children);
  expect(more).toEqual([]);
  expect(mark?.tagName.toLowerCase()).toBe("svg");
  expect(mark?.getAttribute("class")).toBe("mark");
  expect(mark?.getAttribute("aria-hidden")).toBe("true");
  expect(mark?.textContent).toBe("");
  expect(mark?.querySelector("title, desc, text")).toBeNull();
  expect([heading?.tagName, heading?.textContent]).toEqual(["H1", "Sign in"]);
  expect(form?.tagName).toBe("FORM");
  expect(main.textContent).toBe("Sign inEmailPasswordSign in");
});

// protects=the owner's sign-in, the page for an address with no company, and sign-up are the same card with no bar, no mark and nothing added inside `main`;
// fails_when=one of the three gains a header, a mark or a word, or loses its `main.signin`;
// no_claim=requests are stubbed; sign-up is drawn with a link that the stub calls dead.
test.each([
  [
    "/portal/signin/01960000-0000-7000-8000-00000000000a",
    "Sign inEmailPasswordSign in",
  ],
  [
    "/portal/signin",
    "Sign inUse the sign-in address your management company gave you.",
  ],
  [
    "/portal/activate",
    "This link has expired or has already been used. Ask your management company for a new one.",
  ],
])("%s is a card with no bar and no mark", async (path, text) => {
  vi.stubGlobal("location", {
    pathname: path,
    assign: vi.fn(),
    origin: "https://homes.example.com",
  });
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/portal/me": () => json(401, { detail: "Unauthorized" }),
  });
  const { container } = renderAt(path, <Root />);
  await vi.waitFor(() =>
    expect(screen.getByRole("main").textContent).toBe(text),
  );
  const main = screen.getByRole("main");
  expect(main.className).toBe("signin");
  expect(container.firstElementChild).toBe(main);
  expect(container.querySelector("header, nav, svg")).toBeNull();
});

// protects=the states of the close desk are pills of the colours the look spec's table gives them: a condition that holds green and one that stops the close amber; a card To decide, Out of date or Needs a person amber, Closed green, Not used grey; a step To decide amber, Approved green, Rejected grey; and "In balance" green by the style sheet with no class added;
// fails_when=one of them is plain text, has another colour, shares its pill with other text, or `p.in-balance` is given a class;
// no_claim=requests are stubbed; the page's own test holds every word of it.
test("the states of the close desk are pills of the look's colours", async () => {
  const period = {
    label: "2025-01",
    first_day: "2025-01-01",
    last_day: "2025-01-31",
  };
  const account = {
    id: "01960000-0000-7000-8000-0000000000d1",
    name: "Operating account",
  };
  const step = (number: number, status: string) => ({
    number,
    command: "close_period",
    proposal_id: `01960000-0000-7000-8000-0000000000e${number}`,
    status,
    bank_account: null,
    line: null,
  });
  const preparation = (number: number, state: string, statuses: string[]) => ({
    id: `01960000-0000-7000-8000-0000000000f${number}`,
    number,
    period,
    outcome: state === "needs_person" ? "needs_person" : "prepared",
    reason: state === "needs_person" ? "not_tied" : null,
    prepared_at: "2026-12-01T17:03:11.482913Z",
    state,
    steps: statuses.map((status, index) => step(index + 1, status)),
  });
  stubFetch({
    [`GET ${UNDER}/close-desk`]: () =>
      json(200, {
        association: ASSOCIATION,
        month: {
          period,
          readiness: "ready",
          entries: 3,
          conditions: [
            { code: "not_tied", holds: true, detail: null, bank_account: null },
            {
              code: "not_reconciled",
              holds: false,
              detail: account.name,
              bank_account: account,
            },
          ],
          accounts: [
            {
              bank_account: account,
              statement: {
                opening_balance_cents: 0,
                closing_balance_cents: 100,
                line_count: 0,
              },
              lines: { matched: 0, by_rule: 0, to_record: 0, unplaced: 0 },
              to_record: [],
              unplaced: [],
              after: {
                ledger_balance_cents: 100,
                deposits_in_transit_cents: 0,
                outstanding_payments_cents: 0,
                difference_cents: 0,
              },
            },
          ],
        },
        preparations: [
          preparation(5, "waiting", ["pending"]),
          preparation(4, "changed", ["pending"]),
          preparation(3, "not_used", ["approved", "rejected"]),
          preparation(2, "needs_person", []),
          preparation(1, "closed", ["approved"]),
        ],
      }),
  });
  renderPage("close", <CloseDesk />);

  // A condition of the close: alone in its cell.
  const holds = await screen.findByText("Holds");
  expect(pillIn(holds.closest("td"))).toBe("pill green");
  expect(pillIn(screen.getByText("Stops the close").closest("td"))).toBe(
    "pill amber",
  );
  // In balance: green by the style sheet, with no class added.
  expect(screen.getByText("In balance").className).toBe("in-balance");
  expect(screen.getByText("In balance").tagName).toBe("P");

  // A card that waits and a step that waits both read "To decide": a
  // card's pill is found in its head, and a step's in its row.
  const pillsIn = (place: string, text: string) =>
    Array.from(document.querySelectorAll<HTMLElement>(place)).filter(
      (pill) => pill.textContent === text,
    );

  // What a card has come to.
  for (const [text, colour] of [
    ["To decide", "amber"],
    ["Out of date", "amber"],
    ["Needs a person", "amber"],
    ["Closed", "green"],
    ["Not used", "grey"],
  ]) {
    const [pill, ...others] = pillsIn(".close-head .pill", text as string);
    expect(others, text).toEqual([]);
    expect(pill?.className, text).toBe(`pill ${colour}`);
    expect(pill?.tagName, text).toBe("SPAN");
    expect(pill?.children, text).toHaveLength(0);
  }
  // Where a step's proposal stands: alone in its cell.
  for (const [text, colour] of [
    ["To decide", "amber"],
    ["Approved", "green"],
    ["Rejected", "grey"],
  ]) {
    for (const pill of pillsIn(".close-steps tbody .pill", text as string)) {
      expect(pillIn(pill.closest("td")), text).toBe(`pill ${colour}`);
    }
  }
  expect(pillsIn(".close-steps tbody .pill", "To decide")).toHaveLength(2);
  expect(screen.getAllByText("Approved")).toHaveLength(2);
  expect(screen.getAllByText("Rejected")).toHaveLength(1);
  // And nothing else on the page reads "To decide": one card and two steps.
  expect(screen.getAllByText("To decide")).toHaveLength(3);
});

// --- The vendors' records (docs/specs/v2-vendor-records.md, V2-30) ----------

type VendorDetail = components["schemas"]["VendorDetailOut"];
type VendorItem = components["schemas"]["VendorListOut"];

const VENDOR_ID = "01960000-0000-7000-8000-0000000000e1";

// protects=V2-30: a vendor's standing that is not good is an amber pill on the list of the vendors, on a vendor's page and on a bill's row, since a person must act; a vendor that is not active is a grey pill; and good standing, a row that is in force, replaced or on file, and a year's verdict are plain words and no pills;
// fails_when=the standing's pill has another colour on one of the three pages or is plain text, "Inactive" is not grey, or "In good standing", "In force", "Replaced", "On file", "Reached" or "Not reached" stands in a pill;
// no_claim=requests are stubbed, and the pages read the clock for the day they ask with: nothing here depends on that day. The colours are the style sheet's.
test("a standing is an amber pill on its three pages, and good standing and a verdict are plain words", async () => {
  const item = (number: number, more: Partial<VendorItem>): VendorItem => ({
    id: `01960000-0000-7000-8000-0000000000e${number}`,
    name: `Vendor ${number}`,
    trade: "plumbing",
    is_active: true,
    bill_count: 0,
    billed_cents: 0,
    paid_cents: 0,
    waiting_cents: 0,
    standing: { state: "good", soon_days: 30 },
    ...more,
  });
  const detail: VendorDetail = {
    id: VENDOR_ID,
    name: "Evergreen Landscaping",
    trade: "landscaping",
    email: null,
    phone: null,
    is_active: false,
    totals: {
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
    },
    by_association: [],
    by_month: [],
    standing: {
      state: "insurance_expiring",
      soon_days: 30,
      on: "2026-12-15",
      tax_form_on_file: true,
      insured_through: "2027-01-09",
      licensed_through: "2031-03-01",
      insurance_missing: false,
      insurance_below: false,
    },
    requirement: null,
    tax_forms: [
      {
        id: "01960000-0000-7000-8000-0000000000f2",
        received_on: "2024-10-11",
        tax_classification: "partnership",
        state: "on_file",
      },
      {
        id: "01960000-0000-7000-8000-0000000000f1",
        received_on: "2023-10-11",
        tax_classification: "partnership",
        state: "replaced",
      },
    ],
    insurance: [
      {
        id: "01960000-0000-7000-8000-0000000000c2",
        kind: "general_liability",
        carrier: "Elmhollow General Mutual",
        policy_number: "DEMO-GL-324798",
        begins_on: null,
        each_occurrence_cents: null,
        total_cents: null,
        insured_name: null,
        also_insured: [],
        name_differs: false,
        expires_on: "2027-01-09",
        state: "expiring",
      },
      {
        id: "01960000-0000-7000-8000-0000000000c1",
        kind: "general_liability",
        carrier: "Elmhollow General Mutual",
        policy_number: "DEMO-GL-324798",
        begins_on: null,
        each_occurrence_cents: null,
        total_cents: null,
        insured_name: null,
        also_insured: [],
        name_differs: false,
        expires_on: "2026-05-01",
        state: "replaced",
      },
    ],
    licenses: [
      {
        id: "01960000-0000-7000-8000-0000000000d2",
        license_number: "DEMO-LIC-517231",
        issued_by: "Demo licensing board",
        expires_on: "2031-09-01",
        state: "in_force",
      },
      {
        id: "01960000-0000-7000-8000-0000000000d1",
        license_number: "DEMO-LIC-517232",
        issued_by: "Demo licensing board",
        expires_on: "2026-09-01",
        state: "expired",
      },
    ],
    by_year: [
      {
        year: 2025,
        threshold: { cents: 60000, read_in: "The instructions of the test" },
        associations: [
          { association: ASSOCIATION, paid_cents: 60000, reached: true },
          {
            association: {
              id: "01960000-0000-7000-8000-0000000000a2",
              name: "Baker Condominiums",
            },
            paid_cents: 59999,
            reached: false,
          },
        ],
        paid_cents: 119999,
      },
    ],
  };
  const marked: Bill = {
    id: "01960000-0000-7000-8000-0000000000b1",
    vendor: {
      id: VENDOR_ID,
      name: "Evergreen Landscaping",
      standing: { state: "license_expired", soon_days: 30 },
    },
    invoice_number: "LS-001",
    invoice_date: "2025-01-20",
    due_date: "2025-02-19",
    due_stored: false,
    description: "January mowing",
    amount_cents: 1250000,
    account: { code: "6100", name: "Landscaping" },
    fund: "operating",
    status: "paid",
    approval: null,
    payment: null,
  };
  stubFetch({
    "GET /api/liability-requirement": () =>
      json(200, { requirement: null, counts: null }),
    "GET /api/vendors": () =>
      json(200, {
        items: [
          item(1, {
            name: "No Form Paving",
            is_active: false,
            standing: { state: "no_tax_form", soon_days: 30 },
          }),
          item(2, { name: "Good Plumbing" }),
          item(3, {
            name: "Bare Roofing",
            standing: { state: "insurance_missing", soon_days: 30 },
          }),
          item(4, {
            name: "Low Paving",
            standing: { state: "insurance_below", soon_days: 30 },
          }),
        ],
        next_cursor: null,
      }),
    [`GET /api/vendors/${VENDOR_ID}`]: () => json(200, detail),
    // The card "Portal access" of a vendor's page asks for itself
    // (docs/specs/m3-5-a-vendors-own-view.md). Its reading is listed and
    // never answered here, so that the card stays at its line of waiting
    // and adds no pill to the lists below: the pill of a vendor's access
    // is held in pages/VendorPortalAccess.test.tsx.
    [`GET /api/vendors/${VENDOR_ID}/portal`]: () =>
      new Promise<Response>(() => {}),
    [`GET ${UNDER}/bills`]: () =>
      json(200, { items: [marked], next_cursor: null }),
    [`GET ${UNDER}/bills/summary`]: () =>
      json(200, {
        open: { count: 0, amount_cents: 0 },
        approved: { count: 0, amount_cents: 0 },
        waiting: { count: 0, amount_cents: 0 },
        overdue: { count: 0, amount_cents: 0 },
      }),
  });
  const pills = (scope: ParentNode) =>
    Array.from(scope.querySelectorAll(".pill"), (pill) => [
      pill.textContent,
      pill.className,
    ]);
  /** Whether those words stand in the page, and in no pill. */
  const plain = (scope: HTMLElement, words: string) => {
    const found = within(scope).getAllByText(words);
    expect(found.length, words).toBeGreaterThan(0);
    for (const element of found) {
      expect(element.closest(".pill"), words).toBeNull();
    }
  };

  // The list: the grey pill and the amber one, and nothing for a vendor
  // in good standing.
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const list = renderAt(
    "/vendors",
    <Routes>
      <Route path="/vendors" element={<Vendors />} />
    </Routes>,
  );
  await screen.findByText("Good Plumbing");
  expect(pills(list.container)).toEqual([
    ["Inactive", "pill grey"],
    ["No tax form on file", "pill amber"],
    ["No liability insurance on file", "pill amber"],
    ["Insurance below what is required", "pill amber"],
  ]);
  list.unmount();
  queryClient.clear();

  // A vendor's page: the grey pill, the standing's amber one, and an
  // amber one for each row that expires soon or has run out.
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const page = renderAt(
    `/vendors/${VENDOR_ID}`,
    <Routes>
      <Route path="/vendors/:vendorId" element={<Vendor />} />
    </Routes>,
  );
  await screen.findByRole("table", { name: "Payments by year" });
  expect(pills(page.container)).toEqual([
    ["Inactive", "pill grey"],
    ["Insurance expires within 30 days", "pill amber"],
    ["Expires within 30 days", "pill amber"],
    ["Expired", "pill amber"],
  ]);
  // A row that is in force, replaced or on file, and a year's verdict,
  // are plain words.
  for (const words of [
    "In force",
    "Replaced",
    "On file",
    "Reached",
    "Not reached",
  ]) {
    plain(page.container, words);
  }
  page.unmount();
  queryClient.clear();

  // Good standing on a vendor's page: plain words.
  stubFetch({
    [`GET /api/vendors/${VENDOR_ID}`]: () =>
      json(200, {
        ...detail,
        is_active: true,
        standing: { ...detail.standing, state: "good" },
        insurance: [],
        licenses: [],
      }),
    [`GET /api/vendors/${VENDOR_ID}/portal`]: () =>
      new Promise<Response>(() => {}),
  });
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const good = renderAt(
    `/vendors/${VENDOR_ID}`,
    <Routes>
      <Route path="/vendors/:vendorId" element={<Vendor />} />
    </Routes>,
  );
  await screen.findByText("In good standing");
  plain(good.container, "In good standing");
  expect(pills(good.container)).toEqual([]);
  good.unmount();
  queryClient.clear();

  // A bill's row: the amber pill after the vendor's link, beside the
  // bill's own status.
  stubFetch({
    [`GET ${UNDER}/bills`]: () =>
      json(200, { items: [marked], next_cursor: null }),
    [`GET ${UNDER}/bills/summary`]: () =>
      json(200, {
        open: { count: 0, amount_cents: 0 },
        approved: { count: 0, amount_cents: 0 },
        waiting: { count: 0, amount_cents: 0 },
        overdue: { count: 0, amount_cents: 0 },
      }),
  });
  const bills = renderPage("bills", <Bills />, "?status=all");
  await screen.findByText("LS-001");
  expect(pills(bills.container)).toEqual([
    ["License expired", "pill amber"],
    ["Paid", "pill green"],
  ]);
});

// --- Names and records (docs/specs/n1-names-and-records.md, N1-38) ----------

type StaffMember = components["schemas"]["StaffMemberOut"];
type AgentRecord = components["schemas"]["AgentRecordOut"];
type RunItem = components["schemas"]["AgentRunOut"];

// protects=N1-38 and look rule 5: on the Staff page a name, a role and the words that stand where a person has no name are plain words in their cells, and the button a row offers is a button and no pill; on the Agents page no element of an agent's card is a pill: a count is a label and a whole number with no class of their own, a count the record cannot establish has no row, and the status of a run under the cards is still the pill it was;
// fails_when=a role, a name or "No name set" stands in a pill or in an element that carries a colour's class, the row's button is given a pill's classes, an element of a card carries the class `pill` or a colour's class, a count's label or its number carries a class or holds an element, a label is not one of the table's seven, or the status of a run of the list is no pill any more;
// no_claim=requests are stubbed: the Staff page asks `GET /api/staff`, and the list of the runs `GET /api/agent-runs` and then `GET /api/agent-records`, and nothing else. The Staff page's form is not opened here. That a count's label is muted and its number in the ink, on no ground, is the style sheet's, which styles.test.ts reads.
test("a role, the words for no name and a count of an agent's card are plain words, and no pills", async () => {
  const { Staff } = await import("./pages/Staff");
  const { AgentRuns } = await import("./pages/AgentRuns");
  const { AGENT_RECORD, NO_NAME, STAFF_ROLE } = await import("./states");
  const pills = (scope: ParentNode) =>
    Array.from(scope.querySelectorAll(".pill"), (pill) => [
      pill.textContent,
      pill.className,
    ]);
  // The class of a pill, and the five a pill's colour is named by.
  const OF_A_PILL = /\b(pill|blue|green|amber|grey|red)\b/;
  const classOf = (element: Element) => element.getAttribute("class") ?? "";

  // The Staff page: four people, one of each role, one with no name.
  const member = (
    number: number,
    role: StaffMember["role"],
    name: string | null,
  ): StaffMember => {
    const email = `${role}${number}@alder.example.com`;
    return {
      id: `01960000-0000-7000-8000-0000000007${String(number).padStart(2, "0")}`,
      email,
      name,
      label: name ?? email,
      role,
    };
  };
  const asked = stubFetch({
    "GET /api/staff": () =>
      json(200, {
        items: [
          member(1, "manager", "Dana Whitcombe"),
          member(2, "admin", "Morgan Ellery"),
          member(3, "accountant", "Rafael Ibarrola"),
          member(4, "read_only", null),
        ],
      }),
  });
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const staff = renderAt(
    "/staff",
    <Routes>
      <Route path="/staff" element={<Staff />} />
    </Routes>,
  );
  await screen.findByText("Dana Whitcombe");
  expect(asked.seen()).toEqual(["GET /api/staff"]);
  expect(pills(staff.container)).toEqual([]);
  // A name, an email and a role are the whole text of their cells, with no
  // element in them; the words for no name are one element, and the last
  // cell holds the row's button.
  const rows = Array.from(
    staff.container.querySelectorAll("table.staff tbody tr"),
  );
  expect(
    rows.map((row) =>
      Array.from(row.querySelectorAll("td"), (cell) => [
        cell.textContent,
        cell.children.length,
      ]),
    ),
  ).toEqual([
    [
      ["Dana Whitcombe", 0],
      ["manager1@alder.example.com", 0],
      [STAFF_ROLE.manager, 0],
      ["Change the name", 1],
    ],
    [
      ["Morgan Ellery", 0],
      ["admin2@alder.example.com", 0],
      [STAFF_ROLE.admin, 0],
      ["Change the name", 1],
    ],
    [
      ["Rafael Ibarrola", 0],
      ["accountant3@alder.example.com", 0],
      [STAFF_ROLE.accountant, 0],
      ["Change the name", 1],
    ],
    [
      [NO_NAME, 1],
      ["read_only4@alder.example.com", 0],
      [STAFF_ROLE.read_only, 0],
      ["Set a name", 1],
    ],
  ]);
  // The four roles and the words for no name, written out.
  expect(rows.map((row) => row.querySelectorAll("td")[2]?.textContent)).toEqual(
    ["Manager", "Admin", "Accountant", "Read only"],
  );
  const none = within(staff.container).getByText("No name set");
  expect(none.tagName).toBe("SPAN");
  expect(classOf(none)).toBe("staff-no-name");
  // Nothing of the table carries a pill's class or a colour's, and the
  // row's button is the button every row offers, in its cell.
  const table = staff.container.querySelector("table.staff");
  for (const element of table?.querySelectorAll("*") ?? []) {
    expect(classOf(element), element.outerHTML).not.toMatch(OF_A_PILL);
  }
  for (const row of rows) {
    const button = row.querySelector("td.staff-change > button");
    expect(button?.getAttribute("type")).toBe("button");
    expect(classOf(button as Element)).toBe("primary");
  }
  staff.unmount();
  queryClient.clear();

  // The Agents page: four cards above one run.
  const count = (
    kind: AgentRecord["kind"],
    name: string,
    more: Partial<AgentRecord>,
  ): AgentRecord => ({
    kind,
    name,
    waiting: 0,
    as_proposed: 0,
    changed: null,
    rejected: 0,
    needs_person: 0,
    then_by_hand: null,
    then_set_aside: null,
    read: null,
    nothing_found: null,
    closings_waiting: null,
    closings_as_proposed: null,
    closings_rejected: null,
    posted_alone: null,
    person_asked: null,
    ...more,
  });
  const run: RunItem = {
    id: "invoice-coding:01960000-0000-7000-8000-0000000000f1",
    kind: "invoice_coding",
    agent: {
      id: "01960000-0000-7000-8000-0000000000e1",
      name: "Invoice agent",
    },
    subject: "Invoice DEMO-0001",
    outcome: "approved",
    started_at: "2026-12-01T17:03:11.482913Z",
    detail: null,
  };
  const read = stubFetch({
    "GET /api/agent-runs": () => json(200, { items: [run], next_cursor: null }),
    "GET /api/agent-records": () =>
      json(200, {
        items: [
          count("invoice_coding", "Invoice agent", {
            as_proposed: 1,
            needs_person: 2,
            then_by_hand: 1,
            then_set_aside: 1,
          }),
          count("questionnaire_draft", "Lender questionnaire agent", {
            waiting: 1,
            changed: 1,
          }),
          count("board_report_draft", "Board report agent", { rejected: 1 }),
          count("close_preparation", "Close agent", { as_proposed: 7 }),
        ],
      }),
  });
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const agents = renderAt(
    "/agents",
    <Routes>
      <Route path="/agents" element={<AgentRuns />} />
    </Routes>,
  );
  await screen.findByText("Invoice DEMO-0001");
  await screen.findByRole("heading", {
    level: 2,
    name: "What became of each agent's proposals",
  });
  expect(read.seen().map((request) => request.split("?")[0])).toEqual([
    "GET /api/agent-runs",
    "GET /api/agent-records",
  ]);
  const cards = Array.from(
    agents.container.querySelectorAll("section.agent-card"),
  );
  expect(cards.map((card) => card.querySelector("h3")?.textContent)).toEqual([
    "Invoice agent",
    "Lender questionnaire agent",
    "Board report agent",
    "Close agent",
  ]);
  // A count the record cannot establish has no row.
  expect(cards.map((card) => card.querySelectorAll("dl > div").length)).toEqual(
    [6, 5, 4, 4],
  );
  const labels = Object.values(AGENT_RECORD);
  for (const card of cards) {
    // No element of a card is a pill, or carries a colour's class.
    expect(pills(card)).toEqual([]);
    for (const element of [card, ...card.querySelectorAll("*")]) {
      expect(classOf(element), element.outerHTML).not.toMatch(OF_A_PILL);
    }
    // A count: a label of the table and a whole number, each plain text
    // with no class of its own.
    for (const row of card.querySelectorAll("dl > div")) {
      const label = row.querySelector("dt");
      const number = row.querySelector("dd");
      expect(row.children).toHaveLength(2);
      expect(label?.getAttribute("class")).toBeNull();
      expect(number?.getAttribute("class")).toBeNull();
      expect(label?.children).toHaveLength(0);
      expect(number?.children).toHaveLength(0);
      expect(labels).toContain(label?.textContent);
      expect(number?.textContent).toMatch(/^[0-9]+$/);
    }
  }
  // "Rejected" and "To decide" are states' words elsewhere: on a card each
  // is a count's label, and the page's one pill is the status of the run.
  expect(within(cards[2] as HTMLElement).getByText("Rejected").tagName).toBe(
    "DT",
  );
  expect(within(cards[1] as HTMLElement).getByText("To decide").tagName).toBe(
    "DT",
  );
  expect(pills(agents.container)).toEqual([["Approved", "pill green"]]);
});

// --- When it is due (docs/specs/w1-when-it-is-due.md, W1-37) ----------------

type Questionnaire = components["schemas"]["QuestionnaireItemOut"];
type QuestionnaireDetail = components["schemas"]["QuestionnaireDetailOut"];
type WorkItem = components["schemas"]["WorkItemOut"];
type Queue = components["schemas"]["QueueOut"];

// protects=W1-37 and the look's table of pills: the mark of what is overdue is a pill, amber since a person must act, wherever it stands: under a bill's due day, under a questionnaire's return-by day in the list and after it on the opened questionnaire, and under the day a line of bills or a questionnaire's proposal is due by on Work; and what is no state is no pill: a bill's terms, "No day given", the two sentences of a questionnaire that came with neither, the words before a day on Work, and a lender's contact;
// fails_when=the mark is plain text, has another colour or another class than `pill amber`, as when a page writes a class of its own, shares its pill with other text, a paid bill, a finalized questionnaire or a thing due after the page's day carries it, or the terms, "No day given", a day, "First due", "Return by" or a part of a contact is drawn as a pill;
// no_claim=requests are stubbed, on the fixed day 2026-12-15; the colours are the style sheet's, and that no page writes the word or the class is `states.test.ts`'s.
test("the mark of what is overdue is an amber pill on a bill, a questionnaire and a row of Work, and the words beside it are none", async () => {
  /** Each pill of a scope: its words, its class and how many elements it
   * holds, which is none. */
  const pills = (scope: ParentNode | null | undefined) =>
    Array.from(scope?.querySelectorAll(".pill") ?? [], (pill) => [
      pill.tagName,
      pill.textContent,
      pill.className,
      pill.children.length,
    ]);
  const OVERDUE = ["SPAN", "Overdue", "pill amber", 0];
  /** Whether those words stand in the page, and in no pill. */
  const plain = (scope: HTMLElement, words: string) => {
    const found = within(scope).getAllByText(words, { exact: false });
    expect(found.length, words).toBeGreaterThan(0);
    for (const element of found) {
      expect(element.closest(".pill"), words).toBeNull();
    }
  };

  // A bill that waits past the day nobody gave it, one that waits and is
  // due after the page's day, and a paid one long past its day.
  const bill = (
    number: number,
    status: Bill["status"],
    days: Pick<Bill, "invoice_date" | "due_date" | "due_stored">,
  ): Bill => ({
    id: `01960000-0000-7000-8000-0000000000b${number}`,
    vendor: {
      id: "01960000-0000-7000-8000-0000000000c1",
      name: "Evergreen",
      standing: null,
    },
    invoice_number: `LS-00${number}`,
    ...days,
    description: "January mowing",
    amount_cents: 1250000,
    account: { code: "6100", name: "Landscaping" },
    fund: "operating",
    status,
    approval: null,
    payment: null,
  });
  const assumed = {
    invoice_date: "2025-01-20",
    due_date: "2025-02-19",
    due_stored: false,
  };
  stubFetch({
    [`GET ${UNDER}/bills`]: () =>
      json(200, {
        items: [
          bill(1, "open", assumed),
          bill(2, "open", {
            invoice_date: "2026-12-10",
            due_date: "2026-12-25",
            due_stored: true,
          }),
          bill(3, "paid", assumed),
        ],
        next_cursor: null,
      }),
    [`GET ${UNDER}/bills/summary`]: () =>
      json(200, {
        open: { count: 2, amount_cents: 2500000 },
        approved: { count: 0, amount_cents: 0 },
        waiting: { count: 2, amount_cents: 2500000 },
        overdue: { count: 1, amount_cents: 1250000 },
      }),
  });
  const bills = renderPage("bills", <Bills />, "?status=all");
  await screen.findByText("LS-003");
  // The cell of the invoice day is the second of an admin's row.
  expect(pills(cellOf("LS-001", 1))).toEqual([OVERDUE]);
  expect(pills(cellOf("LS-002", 1))).toEqual([]);
  expect(pills(cellOf("LS-003", 1))).toEqual([]);
  // The mark is the cell's last element, after the terms, which are
  // plain words, as the two days are.
  expect(cellOf("LS-001", 1)?.lastElementChild?.className).toBe("pill amber");
  for (const words of [
    "Net 30, the default",
    "Net 15",
    "Feb 19, 2025",
    "Dec 25, 2026",
  ]) {
    plain(bills.container, words);
  }
  // The row's other pill is its status, and the fourth figure's name is
  // no pill.
  expect(pills(cellOf("LS-001", 8))).toEqual([
    ["SPAN", "To approve", "pill amber", 0],
  ]);
  expect(
    within(bills.container)
      .getAllByText("Overdue")
      .map((element) => element.className),
  ).toEqual(["", "pill amber"]);
  bills.unmount();
  queryClient.clear();

  // The questionnaires: one that is not finished past its day, one with
  // no day, and a finalized one past its day.
  const QUESTIONNAIRE_ID = "01960000-0000-7000-8000-0000000000e1";
  const BARE_ID = "01960000-0000-7000-8000-0000000000e2";
  const questionnaire = (
    id: string,
    lender: string,
    status: Questionnaire["status"],
    returnBy: string | null,
  ): Questionnaire => ({
    id,
    received_date: "2025-03-12",
    return_by: returnBy,
    lender_name: lender,
    association: ASSOCIATION,
    unit: { id: "01960000-0000-7000-8000-0000000000d1", label: "Unit 2" },
    question_count: 1,
    status,
  });
  const listed = [
    questionnaire(QUESTIONNAIRE_ID, "Tessway Mortgage", "new", "2025-03-26"),
    questionnaire(BARE_ID, "Larkmoor Home Loans", "new", null),
    questionnaire(
      "01960000-0000-7000-8000-0000000000e3",
      "Quillhaven Lending",
      "finalized",
      "2025-03-01",
    ),
  ];
  const opened = (
    of: Questionnaire,
    contact: QuestionnaireDetail["contact"],
  ): QuestionnaireDetail => ({
    id: of.id,
    received_date: of.received_date,
    return_by: of.return_by,
    contact,
    lender_name: of.lender_name,
    association: of.association,
    unit: of.unit,
    questions: ["How many pets may a home keep?"],
    status: of.status,
    draft: null,
    answer_sheet: null,
  });
  // A made-up contact: a name nobody has, an address at example.com and
  // a phone number of the world's kind.
  const contact = {
    name: "Marlow Quince",
    email: "marlow.quince@example.com",
    phone: "555-0147",
  };
  stubFetch({
    "GET /api/lender-questionnaires": () =>
      json(200, { items: listed, next_cursor: null }),
    [`GET /api/lender-questionnaires/${QUESTIONNAIRE_ID}`]: () =>
      json(200, opened(listed[0] as Questionnaire, contact)),
    [`GET /api/lender-questionnaires/${BARE_ID}`]: () =>
      json(
        200,
        opened(listed[1] as Questionnaire, {
          name: null,
          email: null,
          phone: null,
        }),
      ),
    [`GET ${UNDER}/questionnaire-options`]: () =>
      json(200, { association: ASSOCIATION, units: [], closed_months: [] }),
  });
  const drawQuestionnaires = (id: string) => {
    queryClient.setQueryData(SESSION_KEY, ADMIN);
    return renderAt(
      `/questionnaires/${id}?status=all`,
      <Routes>
        <Route
          path="/questionnaires/:questionnaireId"
          element={<Questionnaires />}
        />
      </Routes>,
    );
  };
  const first = drawQuestionnaires(QUESTIONNAIRE_ID);
  await screen.findByText("Lender's contact");
  await screen.findByText("Quillhaven Lending");
  const firstCell = (lender: string) =>
    within(first.container.querySelector("table") as HTMLElement)
      .getByText(lender)
      .closest("tr")?.children[0];
  // In the list: the mark under the return-by day of the one that is not
  // finished, and none for the one with no day or for the finalized one.
  expect(pills(firstCell("Tessway Mortgage"))).toEqual([OVERDUE]);
  expect(pills(firstCell("Larkmoor Home Loans"))).toEqual([]);
  expect(pills(firstCell("Quillhaven Lending"))).toEqual([]);
  plain(first.container, "No day given");
  // On the opened one: the mark after the day, and the contact as plain
  // words, each part in a line of its own.
  const returned = first.container.querySelector("dl.questionnaire-return");
  expect(pills(returned)).toEqual([OVERDUE]);
  expect(returned?.querySelector("dd")?.textContent).toBe(
    "Mar 26, 2025 Overdue",
  );
  expect(
    Array.from(
      returned?.querySelectorAll("dd:last-of-type > *") ?? [],
      (line) => [line.className, line.textContent],
    ),
  ).toEqual([
    ["contact-line", contact.name],
    ["contact-line", contact.email],
    ["contact-line", contact.phone],
  ]);
  for (const words of [
    "Return by",
    "Lender's contact",
    contact.name,
    contact.email,
    contact.phone,
  ]) {
    plain(first.container, words);
  }
  first.unmount();
  queryClient.clear();

  // One that came with neither: two sentences, and no pill.
  const bare = drawQuestionnaires(BARE_ID);
  await screen.findByText("No contact was given.");
  expect(
    pills(bare.container.querySelector("dl.questionnaire-return")),
  ).toEqual([]);
  plain(bare.container, "No return-by day was given.");
  plain(bare.container, "No contact was given.");
  bare.unmount();
  queryClient.clear();

  // Work: a questionnaire's proposal past its return-by day, a line of
  // bills whose first bill is overdue, and one whose first is due later.
  const workItem = (
    fields: Partial<WorkItem> & Pick<WorkItem, "target">,
  ): WorkItem => ({
    association: ASSOCIATION,
    date: "2025-03-10",
    title: null,
    agent: null,
    reason: null,
    period: null,
    reconciliation: null,
    count: 1,
    thing: null,
    total_cents: null,
    due: null,
    ...fields,
  });
  const workTarget = (
    page: WorkItem["target"]["page"],
    fields: Partial<WorkItem["target"]>,
  ): WorkItem["target"] => ({
    page,
    association_id: null,
    period: null,
    bank_account_id: null,
    status: null,
    questionnaire_id: null,
    email_id: null,
    round_id: null,
    photograph_id: null,
    violation_id: null,
    question_id: null,
    submission_id: null,
    architectural_request_id: null,
    ...fields,
  });
  const lineOfBills = (status: "open" | "approved", due: string): WorkItem =>
    workItem({
      date: null,
      count: 2,
      total_cents: 2500000,
      due,
      target: workTarget("bills", { association_id: ID, status }),
    });
  const queue: Queue = {
    scope: "all",
    association: null,
    kinds: [
      {
        kind: "proposal",
        count: 1,
        items: [
          workItem({
            title: "finalize_lender_questionnaire",
            agent: "An agent",
            due: "2025-03-26",
            target: workTarget("questionnaire", {
              questionnaire_id: QUESTIONNAIRE_ID,
            }),
          }),
        ],
      },
      { kind: "invoice_email", count: 0, items: [] },
      {
        kind: "bill_to_approve",
        count: 2,
        items: [lineOfBills("open", "2027-01-09")],
      },
      {
        kind: "bill_to_pay",
        count: 2,
        items: [lineOfBills("approved", "2025-03-04")],
      },
      { kind: "bank_to_reconcile", count: 0, items: [] },
      { kind: "month_to_close", count: 0, items: [] },
      { kind: "packet_to_make", count: 0, items: [] },
    ],
  };
  stubFetch({ "GET /api/work/queue": () => json(200, queue) });
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const work = renderAt(
    "/work?scope=all",
    <Routes>
      <Route path="/work" element={<Work />} />
    </Routes>,
  );
  await screen.findAllByText("First due");
  // The day's cell is the third of a row: the row's heading and the
  // detail stand before it.
  const dayCells = Array.from(
    work.container.querySelectorAll("table.work tbody tr"),
    (row) => row.children[2],
  );
  expect(dayCells.map((cell) => cell?.textContent)).toEqual([
    "Mar 10, 2025Return by Mar 26, 2025Overdue",
    "First due Jan 9, 2027",
    "First due Mar 4, 2025Overdue",
  ]);
  expect(dayCells.map(pills)).toEqual([[OVERDUE], [], [OVERDUE]]);
  // The whole page holds no other pill, and the words before a day and
  // the days are plain.
  expect(pills(work.container)).toEqual([OVERDUE, OVERDUE]);
  for (const words of ["First due", "Return by", "Mar 4, 2025"]) {
    plain(work.container, words);
  }
});

// --- Who checked and what was sent
// (docs/specs/r1-who-checked-and-what-was-sent.md, R1-33) --------------------

type PacketList = components["schemas"]["BoardPacketList"];
type Actor = components["schemas"]["ActorOut"];

// protects=R1-33 and the look's table of pills: no state of who checked and what was sent is a pill, since none says that a person must act: "Not reviewed" and the sentence of a review on the Bank page, "Not given" and "Not ratified" on the Board packets page, "Not sent" on an answer sheet, and "Earlier record" at the head of a quiet line on both; the pill "Reconciled" stands alone in its paragraph, with the day and who reconciled beside it as plain words; and a button a packet's row offers is a button and no pill;
// fails_when=one of the five is drawn in an element with a pill's class, as when "Not reviewed" is an amber pill, or shares an element with a pill; the paragraph of a reconciled month holds a second pill, or the day or who reconciled is drawn inside the pill; a review, the reviewer's payments, a record's day, its way, who recorded it, the line on what a record is or the preparer's block is a pill; a row's button of the packets has a pill's class or stands on a pill; or one of the three pages gains a pill beside those it had;
// no_claim=requests are stubbed; the colours are the style sheet's, and that no page writes the five words or the class of a pill of a colour is `states.test.ts`'s. A questionnaire's own state stays the green pill it was, and is held here only by the list of the page's pills.
test("the words of who checked and what was sent are plain words, and the pill Reconciled stands alone", async () => {
  /** Each pill of a scope: its words and its class. */
  const pills = (scope: ParentNode | null | undefined) =>
    Array.from(scope?.querySelectorAll(".pill") ?? [], (pill) => [
      pill.textContent,
      pill.className,
    ]);
  /** Whether those words stand in the scope, and in no pill. */
  const plain = (scope: HTMLElement, words: string) => {
    const found = within(scope).getAllByText(words, { exact: false });
    expect(found.length, words).toBeGreaterThan(0);
    for (const element of found) {
      expect(element.closest(".pill"), words).toBeNull();
      expect(element.querySelector(".pill"), words).toBeNull();
    }
  };
  const MANAGER: Actor = {
    type: "staff",
    id: "01960000-0000-7000-8000-000000000002",
    label: "manager@alder.example.com",
  };

  // The Bank page, for a month the system reconciled: first with no
  // review, as the admin sees it, and then with one.
  const bankRoutes = (reviewed: boolean) => ({
    [`GET ${UNDER}/bank-accounts`]: () =>
      json(200, {
        items: [
          {
            id: "01960000-0000-7000-8000-0000000000d1",
            name: "Operating account",
            account: { code: "1000", name: "Operating cash" },
            fund: { code: "operating", name: "Operating fund" },
            opened_on: "2025-01-01",
          },
        ],
      }),
    [`GET ${UNDER}/periods`]: () =>
      json(200, { items: [period("2025-02", true)] }),
    "GET /api/bank-accounts/01960000-0000-7000-8000-0000000000d1/reconciliation":
      () => {
        const answer = reconciliation("reconciled");
        return json(200, {
          ...answer,
          review: reviewed
            ? {
                ...answer.review,
                reviewed_at: "2026-12-02T23:30:00.000000Z",
                reviewed_by: MANAGER,
                reviewer_payments: 21,
              }
            : answer.review,
        });
      },
  });
  stubFetch(bankRoutes(false));
  const bank = renderPage("bank", <Bank />);
  await screen.findByText("Not reviewed");
  // The pill is alone in its paragraph: the day and who reconciled stand
  // beside it, each in a span of its own with no pill's class.
  const state = bank.container.querySelector("p.reconciliation-state");
  expect(
    Array.from(state?.children ?? [], (part) => [
      part.tagName,
      part.className,
      part.textContent,
    ]),
  ).toEqual([
    ["SPAN", "pill green", "Reconciled"],
    ["SPAN", "reconciled-on", "on Dec 1, 2026"],
    ["SPAN", "reconciled-by", "by The system"],
  ]);
  expect(pills(state)).toEqual([["Reconciled", "pill green"]]);
  // "Not reviewed" is plain words in a paragraph of its own, and nothing
  // of the review is a pill: not the line, and not the button.
  const review = bank.container.querySelector("div.review") as HTMLElement;
  const line = review.querySelector("p.review-line");
  expect([line?.className, line?.textContent, line?.children.length]).toEqual([
    "review-line",
    "Not reviewed",
    0,
  ]);
  expect(pills(review)).toEqual([]);
  expect(
    within(review).getByRole("button", { name: "Record my review" }).className,
  ).not.toMatch(/\bpill\b/);
  // The page's pills are the two it had: the month's state and the
  // reconciliation's.
  expect(pills(bank.container)).toEqual([
    ["Closed", "period-status pill green"],
    ["Reconciled", "pill green"],
  ]);
  bank.unmount();
  queryClient.clear();

  stubFetch(bankRoutes(true));
  const reviewed = renderPage("bank", <Bank />);
  await screen.findByText(/^Reviewed by/);
  const said = reviewed.container.querySelector("div.review") as HTMLElement;
  // A review is a sentence with the person and the day, and the
  // reviewer's payments a second one: neither is a pill.
  expect(
    Array.from(said.children, (part) => [
      part.tagName,
      part.className,
      part.textContent,
    ]),
  ).toEqual([
    [
      "P",
      "review-line",
      "Reviewed by manager@alder.example.com on Dec 2, 2026",
    ],
    [
      "P",
      "review-payments",
      "The reviewer made 21 payments of this association dated in February 2025.",
    ],
  ]);
  expect(pills(said)).toEqual([]);
  expect(pills(reviewed.container)).toEqual([
    ["Closed", "period-status pill green"],
    ["Reconciled", "pill green"],
  ]);
  reviewed.unmount();
  queryClient.clear();

  // The Board packets page: February's packet with nothing recorded, and
  // January's given twice and ratified once.
  const packet = (
    number: number,
    label: string,
    records: Pick<PacketList["items"][number], "deliveries" | "ratifications">,
  ): PacketList["items"][number] => ({
    id: `01960000-0000-7000-8000-0000000000f${number}`,
    period: {
      label,
      first_day: `${label}-01`,
      last_day: `${label}-28`,
    },
    version: 1,
    has_note: false,
    made_at: "2026-11-27T22:30:00.000000Z",
    made_by: MANAGER,
    ...records,
  });
  const packets: PacketList = {
    association: ASSOCIATION,
    items: [
      packet(1, "2025-02", { deliveries: [], ratifications: [] }),
      packet(2, "2025-01", {
        deliveries: [
          {
            id: "01960000-0000-7000-8000-0000000000f3",
            given_on: "2026-11-30",
            method: "meeting",
            given_to: "The five directors",
            recorded_by: MANAGER,
            recorded_at: "2026-12-01T02:30:00.000000Z",
          },
          {
            id: "01960000-0000-7000-8000-0000000000f4",
            given_on: "2026-11-28",
            method: "email",
            given_to: "The board",
            recorded_by: MANAGER,
            recorded_at: "2026-11-27T22:30:00.000000Z",
          },
        ],
        ratifications: [
          {
            id: "01960000-0000-7000-8000-0000000000f5",
            ratified_on: "2026-12-10",
            recorded_by: MANAGER,
            recorded_at: "2026-12-01T02:30:00.000000Z",
          },
        ],
      }),
    ],
    drafts_to_decide: [],
  };
  // No month of the association is closed any more, so that the list of
  // what boards commonly review, which reads two things more, is not
  // drawn: a packet's row and its buttons are.
  stubFetch({
    [`GET ${UNDER}/board-packets`]: () => json(200, packets),
    [`GET ${UNDER}/periods`]: () =>
      json(200, { items: [period("2025-03", false)] }),
  });
  const board = renderPage("board-packets", <BoardPackets />);
  await screen.findByText("Not given");
  const table = board.container.querySelector("table.packets") as HTMLElement;
  // The page holds no pill at all: not in a row, and not in the line
  // under the table.
  expect(pills(board.container)).toEqual([]);
  // "Not given" and "Not ratified" are plain words in a paragraph of
  // their own, and so are a record's lines and an earlier record's.
  expect(
    Array.from(
      table.querySelectorAll("td.signoff-cell > p, td.signoff-cell > div > p"),
      (line) => [line.className, line.textContent],
    ),
  ).toEqual([
    ["signoff-none", "Not given"],
    ["signoff-none", "Not ratified"],
    ["signoff-day", "Nov 30, 2026"],
    ["signoff-how", "At a meeting, to The five directors"],
    ["signoff-by", "Recorded by manager@alder.example.com on Dec 1, 2026"],
    [
      "signoff-earlier",
      "Earlier record: Nov 28, 2026 · By email, to The board · Recorded by manager@alder.example.com on Nov 27, 2026",
    ],
    ["signoff-day", "Dec 10, 2026"],
    ["signoff-by", "Recorded by manager@alder.example.com on Dec 1, 2026"],
  ]);
  for (const words of [
    "Not given",
    "Not ratified",
    "Earlier record",
    "The product sent nothing to the board.",
  ]) {
    plain(board.container, words);
  }
  // A row's button is the button a row of a table offers, and no pill:
  // two for each packet, each in a cell of what was recorded.
  const buttons = within(table).getAllByRole("button");
  expect(
    buttons.map((button) => [
      button.textContent,
      button.className,
      button.parentElement?.className,
      button.closest(".pill"),
    ]),
  ).toEqual([
    ["Record given", "primary", "signoff-cell", null],
    ["Record ratified", "primary", "signoff-cell", null],
    ["Record given", "primary", "signoff-cell", null],
    ["Record ratified", "primary", "signoff-cell", null],
  ]);
  board.unmount();
  queryClient.clear();

  // An answer sheet: one that nobody recorded as sent, and one recorded
  // twice.
  const SENT_ID = "01960000-0000-7000-8000-0000000000e4";
  const NOT_SENT_ID = "01960000-0000-7000-8000-0000000000e5";
  const finalized = (
    id: string,
    deliveries: NonNullable<QuestionnaireDetail["answer_sheet"]>["deliveries"],
  ): QuestionnaireDetail => ({
    id,
    received_date: "2025-03-12",
    return_by: null,
    contact: { name: null, email: null, phone: null },
    lender_name: "Larkmoor Home Loans",
    association: ASSOCIATION,
    unit: { id: "01960000-0000-7000-8000-0000000000d1", label: "Unit 2" },
    questions: ["How many pets may a home keep?"],
    status: "finalized",
    draft: null,
    answer_sheet: {
      id: `${id.slice(0, -2)}a${id.slice(-1)}`,
      finalized_at: "2026-11-27T22:30:00.000000Z",
      finalized_by: MANAGER,
      as_of: { label: "2025-01", last_day: "2025-01-31" },
      answers: [
        {
          question: 1,
          label: "not_found",
          answer: "Nothing on file answers this question.",
          value: null,
          sources: [],
        },
      ],
      company_name: "Alder Management",
      deliveries,
    },
  });
  const listed = (id: string): Questionnaire => ({
    id,
    received_date: "2025-03-12",
    return_by: null,
    lender_name: "Larkmoor Home Loans",
    association: ASSOCIATION,
    unit: { id: "01960000-0000-7000-8000-0000000000d1", label: "Unit 2" },
    question_count: 1,
    status: "finalized",
  });
  stubFetch({
    "GET /api/lender-questionnaires": () =>
      json(200, {
        items: [listed(SENT_ID), listed(NOT_SENT_ID)],
        next_cursor: null,
      }),
    [`GET /api/lender-questionnaires/${NOT_SENT_ID}`]: () =>
      json(200, finalized(NOT_SENT_ID, [])),
    [`GET /api/lender-questionnaires/${SENT_ID}`]: () =>
      json(
        200,
        finalized(SENT_ID, [
          {
            id: "01960000-0000-7000-8000-0000000000e6",
            sent_on: "2026-11-30",
            method: "email",
            sent_to: "Larkmoor Home Loans",
            recorded_by: MANAGER,
            recorded_at: "2026-12-01T02:30:00.000000Z",
          },
          {
            id: "01960000-0000-7000-8000-0000000000e7",
            sent_on: "2026-11-28",
            method: "mail",
            sent_to: "The lender's office",
            recorded_by: MANAGER,
            recorded_at: "2026-11-27T22:30:00.000000Z",
          },
        ]),
      ),
    [`GET ${UNDER}/questionnaire-options`]: () =>
      json(200, { association: ASSOCIATION, units: [], closed_months: [] }),
  });
  const drawQuestionnaire = (id: string) => {
    queryClient.setQueryData(SESSION_KEY, ADMIN);
    return renderAt(
      `/questionnaires/${id}?status=all`,
      <Routes>
        <Route
          path="/questionnaires/:questionnaireId"
          element={<Questionnaires />}
        />
      </Routes>,
    );
  };
  const notSent = drawQuestionnaire(NOT_SENT_ID);
  await screen.findByText("Not sent");
  const record = notSent.container.querySelector(
    "div.sheet-sent",
  ) as HTMLElement;
  // "Not sent" is plain words in a paragraph of its own, and nothing of
  // the record or of the preparer's block is a pill.
  const none = record.querySelector("p.signoff-none");
  expect([none?.className, none?.textContent, none?.children.length]).toEqual([
    "signoff-none",
    "Not sent",
    0,
  ]);
  expect(pills(record)).toEqual([]);
  expect(pills(notSent.container.querySelector("div.preparer"))).toEqual([]);
  plain(notSent.container, "The product sent nothing to the lender.");
  plain(notSent.container, "Prepared by");
  // The page's pills are the ones it had: the state of each of the two
  // questionnaires in the list and of the open one in its head, and the
  // label of the sheet's one answer.
  expect(pills(notSent.container).map(([words]) => words)).toEqual([
    "Finalized",
    "Finalized",
    "Finalized",
    "Not found",
  ]);
  notSent.unmount();
  queryClient.clear();

  const sent = drawQuestionnaire(SENT_ID);
  await screen.findByText(/^Earlier record/);
  const sentRecord = sent.container.querySelector(
    "div.sheet-sent",
  ) as HTMLElement;
  expect(
    Array.from(
      sentRecord.querySelectorAll(":scope > p, :scope > div > p"),
      (line) => [line.className, line.textContent],
    ),
  ).toEqual([
    [
      "signoff-note",
      "What stands here is what the person named recorded. The product sent nothing to the lender.",
    ],
    ["signoff-day", "Nov 30, 2026"],
    ["signoff-how", "By email, to Larkmoor Home Loans"],
    ["signoff-by", "Recorded by manager@alder.example.com on Dec 1, 2026"],
    [
      "signoff-earlier",
      "Earlier record: Nov 28, 2026 · By mail, to The lender's office · Recorded by manager@alder.example.com on Nov 27, 2026",
    ],
  ]);
  expect(pills(sentRecord)).toEqual([]);
  plain(sent.container, "Earlier record");
  expect(pills(sent.container).map(([words]) => words)).toEqual([
    "Finalized",
    "Finalized",
    "Finalized",
    "Not found",
  ]);
});

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { expect, test } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { InvoiceInbox } from "./InvoiceInbox";

type Email = components["schemas"]["InvoiceEmailOut"];
type Detail = components["schemas"]["InvoiceEmailDetailOut"];
type Proposal = components["schemas"]["InvoiceProposalOut"];
type Role = StaffUser["role"];

const LIST_PATH = "/api/invoice-emails";
const LIST = `GET ${LIST_PATH}`;
const APPROVE_PATH = "/api/commands/approve_proposal";
const REJECT_PATH = "/api/commands/reject_proposal";
const APPROVE = `POST ${APPROVE_PATH}`;
const REJECT = `POST ${REJECT_PATH}`;

const NOT_SAVED = "Could not save. Try again.";
const ROLES: Role[] = ["admin", "manager", "accountant", "read_only"];
const BODY =
  "Bill to: Abbott Townhomes\nInvoice number: GW-1001\n\nMowing of the common areas\n\nAmount due: $1,250.00";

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

function email(number: number, status: Email["status"]): Email {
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
    association: {
      id: "01960000-0000-7000-8000-0000000000a1",
      name: "Abbott Townhomes",
    },
    vendor: {
      id: "01960000-0000-7000-8000-0000000000c1",
      name: "Greenway Lawn Care",
    },
    account: { code: "6100", name: "Landscaping" },
    fund: { code: "operating", name: "Operating fund" },
    invoice_number: `GW-100${number}`,
    invoice_date: "2025-03-10",
    amount_cents: 125000,
    description: "Mowing of the common areas",
  };
}

function detail(item: Email, body = BODY): Detail {
  const number = Number(item.id.slice(-1));
  const decided: Record<string, Proposal["status"]> = {
    proposed: "pending",
    approved: "approved",
    rejected: "rejected",
  };
  const proposalStatus = decided[item.status];
  // A row's possible duplicates are no part of an opened email, which
  // holds each with the bill it led to.
  const { possible_duplicates: _, ...row } = item;
  return {
    ...row,
    body,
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
    coding:
      item.status === "new"
        ? null
        : {
            outcome: proposalStatus ? "proposed" : "needs_person",
            reason: proposalStatus ? null : "no association is named",
            model: "stand-in",
            coded_at: "2026-11-26T12:00:00.000000Z",
            proposal: proposalStatus ? proposal(number, proposalStatus) : null,
          },
  };
}

// What the list holds of an email whose coding names a proposal, whatever
// became of it: what `proposal` above holds of the three.
const FOUND = {
  association: {
    id: "01960000-0000-7000-8000-0000000000a1",
    name: "Abbott Townhomes",
  },
  vendor: {
    id: "01960000-0000-7000-8000-0000000000c1",
    name: "Greenway Lawn Care",
  },
  amount_cents: 125000,
};

const NEW = email(1, "new");
const PROPOSED: Email = { ...email(2, "proposed"), ...FOUND };
const HANDED: Email = {
  ...email(3, "needs_person"),
  reason: "no association is named",
};
const APPROVED: Email = { ...email(4, "approved"), ...FOUND };
const REJECTED: Email = { ...email(5, "rejected"), ...FOUND };

function page(items: Email[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

function detailOf(item: Email) {
  return `GET ${LIST_PATH}/${item.id}`;
}

/** The page as a signed-in user sees it: the session App fills is set. It
 * is drawn at both of its routes, the list's and an email's. Where no path
 * is given the list holds every email, as it did before it opened on those
 * that are not finished: a test of the page as it opens gives its path. */
function renderPage(
  user: StaffUser | null = ADMIN,
  path = "/invoices?status=all",
) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <Routes>
      <Route path="/invoices" element={<InvoiceInbox />} />
      <Route path="/invoices/:emailId" element={<InvoiceInbox />} />
    </Routes>,
  );
}

async function choose(item: Email) {
  await userEvent.click(
    await screen.findByRole("link", { name: item.subject }),
  );
  // The detail is shown once its heading is.
  await screen.findByRole("heading", { name: item.subject });
}

function decisionButtons(): string[] {
  return screen
    .queryAllByRole("button")
    .map((button) => button.textContent ?? "")
    .filter((text) => ["Approve", "Reject"].includes(text));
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

// protects=a person sees the email as text beside the coding and only the actions their role may take;
// fails_when=markup in a body is rendered, a button shows to the wrong role, or a refusal shows no message;
// no_claim=requests are stubbed.
test("test_inbox_page_actions", async () => {
  // A body that holds markup is shown as those characters, and runs nothing.
  const markup =
    'Bill to: <b>Abbott</b>\n<script>window.planted = "ran"</script>\n<img src=x onerror="window.planted = 1">';
  stubFetch({
    [LIST]: () => json(200, page([PROPOSED])),
    [detailOf(PROPOSED)]: () => json(200, detail(PROPOSED, markup)),
  });
  let view = renderPage(staff("admin"));
  await choose(PROPOSED);
  const body = document.querySelector(".email-body");
  expect(body?.textContent).toBe(markup);
  expect(body?.children).toHaveLength(0);
  expect(document.querySelector("script, b, img")).toBeNull();
  expect((window as { planted?: unknown }).planted).toBeUndefined();
  view.unmount();
  queryClient.clear();

  // Per role: the buttons on an email of each status. Approve and Reject
  // are shown only on a pending proposal, and only to the three roles that
  // may record an invoice.
  const all = [NEW, PROPOSED, HANDED, APPROVED, REJECTED];
  for (const role of ROLES) {
    stubFetch({
      [LIST]: () => json(200, page(all)),
      ...Object.fromEntries(
        all.map((item) => [detailOf(item), () => json(200, detail(item))]),
      ),
    });
    view = renderPage(staff(role));
    for (const item of all) {
      await choose(item);
      const expected =
        item === PROPOSED && role !== "read_only" ? ["Approve", "Reject"] : [];
      expect(decisionButtons(), `${role} ${item.status}`).toEqual(expected);
      // Nothing is said until a person acts.
      expect(screen.queryByRole("alert")).toBeNull();
      expect(screen.queryByLabelText("Reason")).toBeNull();
    }
    view.unmount();
    queryClient.clear();
  }

  // Each refusal is explained, for an approval and for a rejection alike.
  const refusals: [number, string, string][] = [
    [409, "duplicate", "This vendor already has an invoice with that number."],
    [409, "no_period", "The books have no month for that date."],
    [409, "period_closed", "That month is closed."],
    [409, "vendor_inactive", "That vendor is inactive."],
    [403, "forbidden", "Your role cannot do this."],
    [409, "proposal_not_pending", NOT_SAVED],
    [409, "wrong_association", NOT_SAVED],
    [404, "not_found", NOT_SAVED],
    [422, "duplicate", NOT_SAVED],
    [500, "period_closed", NOT_SAVED],
  ];
  for (const [status, code, text] of refusals) {
    for (const decision of ["approve", "reject"] as const) {
      const { calls } = stubFetch({
        [LIST]: () => json(200, page([PROPOSED])),
        [detailOf(PROPOSED)]: () => json(200, detail(PROPOSED)),
        [APPROVE]: () => refusal(status, code),
        [REJECT]: () => refusal(status, code),
      });
      view = renderPage(staff("manager"));
      await choose(PROPOSED);
      if (decision === "approve") {
        await userEvent.click(screen.getByRole("button", { name: "Approve" }));
      } else {
        await userEvent.click(screen.getByRole("button", { name: "Reject" }));
        await userEvent.click(
          screen.getByRole("button", { name: "Record rejection" }),
        );
      }
      const alert = await screen.findByRole("alert");
      expect(alert.textContent, `${decision} ${status} ${code}`).toBe(text);
      // One command was sent, and the email was fetched again.
      const path = decision === "approve" ? APPROVE_PATH : REJECT_PATH;
      expect(await sentTo(calls, path)).toHaveLength(1);
      view.unmount();
      queryClient.clear();
    }
  }
});

// The list shows each email's date, sender, subject and status; the Status
// select fetches again with that filter, and Load more appends a page.
test("lists the emails with their status, filters and loads more", async () => {
  const { seen } = stubFetch({
    [LIST]: (request) => {
      const query = new URL(request.url).searchParams;
      if (query.get("status") === "needs_person") {
        return json(200, page([HANDED]));
      }
      return query.get("cursor") === "after-two"
        ? json(200, page([APPROVED, REJECTED]))
        : json(200, page([NEW, PROPOSED, HANDED], "after-two"));
    },
  });
  renderPage();

  expect(await screen.findByText("Invoice GW-1001")).toBeTruthy();
  const texts = () =>
    screen
      .getAllByRole("row")
      .slice(1)
      .map((row) =>
        within(row)
          .getAllByRole("cell")
          .map((cell) => cell.textContent ?? ""),
      );
  expect(
    screen.getAllByRole("columnheader").map((header) => header.textContent),
  ).toEqual([
    "Received",
    "From",
    "Subject",
    "Association",
    "Vendor",
    "Amount",
    "Status",
  ]);
  expect(texts()).toEqual([
    ["Mar 10, 2025", NEW.from_address, "Invoice GW-1001", "", "", "", "New"],
    [
      "Mar 10, 2025",
      NEW.from_address,
      "Invoice GW-1002",
      "Abbott Townhomes",
      "Greenway Lawn Care",
      "1,250.00",
      "To decide",
    ],
    [
      "Mar 10, 2025",
      NEW.from_address,
      // The subject, and under it the reason.
      "Invoice GW-1003no association is named",
      "",
      "",
      "",
      "Needs a person",
    ],
  ]);
  // No pane while no email is open: the list stands alone.
  expect(document.querySelector(".inbox-detail")).toBeNull();
  expect(screen.queryByText("Choose an email to see it here.")).toBeNull();

  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  expect(await screen.findByText("Invoice GW-1005")).toBeTruthy();
  expect(texts().map((row) => row[6])).toEqual([
    "New",
    "To decide",
    "Needs a person",
    "Approved",
    "Rejected",
  ]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();

  const select = screen.getByLabelText("Status") as HTMLSelectElement;
  expect(Array.from(select.options).map((option) => option.text)).toEqual([
    "Not finished",
    "New",
    "To decide",
    "Needs a person",
    "Approved",
    "Rejected",
    "Recorded by hand",
    "Set aside",
    "All",
  ]);
  await userEvent.selectOptions(select, "Needs a person");
  await screen.findByText("Invoice GW-1003");
  expect(texts()).toHaveLength(1);
  expect(seen()).toEqual([
    "GET /api/invoice-emails?limit=50",
    "GET /api/invoice-emails?limit=50&cursor=after-two",
    "GET /api/invoice-emails?status=needs_person&limit=50",
  ]);
});

// ?status= is used only when it names a status.
test("uses ?status= only when it names a status", async () => {
  const { seen } = stubFetch({ [LIST]: () => json(200, page([APPROVED])) });
  const view = renderPage(ADMIN, "/invoices?status=approved");
  await screen.findByText("Invoice GW-1004");
  expect((screen.getByLabelText("Status") as HTMLSelectElement).value).toBe(
    "approved",
  );
  view.unmount();
  queryClient.clear();
  // A value that names no choice is ignored: the page asks for the emails
  // that are not finished, as with no status in the address.
  renderPage(ADMIN, "/invoices?status=pending");
  await screen.findByText("Invoice GW-1004");
  expect(seen()).toEqual([
    "GET /api/invoice-emails?status=approved&limit=50",
    "GET /api/invoice-emails?status=waiting&limit=50",
  ]);
});

// Choosing a row shows the email beside the list, with the proposal's
// fields under their names.
test("shows the chosen email beside the list with its coding", async () => {
  const { seen } = stubFetch({
    [LIST]: () => json(200, page([PROPOSED, HANDED, NEW])),
    [detailOf(PROPOSED)]: () => json(200, detail(PROPOSED)),
    [detailOf(HANDED)]: () => json(200, detail(HANDED)),
    [detailOf(NEW)]: () => json(200, detail({ ...NEW, subject: "" }, "Hello")),
  });
  renderPage(staff("read_only"));
  await choose(PROPOSED);

  const pane = document.querySelector(".inbox-detail") as HTMLElement;
  const terms = () =>
    Array.from(pane.querySelectorAll("dt")).map((term, index) => [
      term.textContent,
      pane.querySelectorAll("dd")[index]?.textContent,
    ]);
  expect(terms()).toEqual([
    ["From", PROPOSED.from_address],
    ["Received", "Mar 10, 2025"],
    ["Status", "To decide"],
    ["Association", "Abbott Townhomes"],
    ["Vendor", "Greenway Lawn Care"],
    ["Account", "6100 Landscaping (Operating fund)"],
    ["Invoice number", "GW-1002"],
    ["Invoice date", "Mar 10, 2025"],
    ["Amount", "1,250.00"],
    ["Description", "Mowing of the common areas"],
    ["Proposed by", "Invoice agent"],
  ]);
  expect(pane.querySelector(".email-body")?.textContent).toBe(BODY);
  expect(
    document.querySelector("tr.chosen")?.textContent?.includes("GW-1002"),
  ).toBe(true);

  // An email that needs a person shows the reason, and no proposal.
  await choose(HANDED);
  expect(
    within(pane).getByText("Needs a person: no association is named"),
  ).toBeTruthy();
  expect(terms()).toHaveLength(3);

  // An email with no coding says so. With no subject it still has a name.
  await userEvent.click(screen.getByRole("link", { name: "Invoice GW-1001" }));
  await screen.findByRole("heading", { name: "(no subject)" });
  expect(within(pane).getByText("Not coded yet.")).toBeTruthy();
  expect(pane.querySelector(".email-body")?.textContent).toBe("Hello");
  expect(seen().filter((call) => call.includes(NEW.id))).toHaveLength(1);
});

// Loading, empty and error states of the list and of the detail.
test("shows loading, empty and error states", async () => {
  let answer: ((response: Response) => void) | undefined;
  stubFetch({
    [LIST]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  let view = renderPage();
  expect(screen.getByText("Loading the inbox…")).toBeTruthy();
  await expect.poll(() => answer).toBeDefined();
  answer?.(json(200, page([])));
  expect(await screen.findByText("No emails to show.")).toBeTruthy();
  expect(screen.getByLabelText("Status")).toBeTruthy();
  view.unmount();
  queryClient.clear();

  stubFetch({ [LIST]: () => json(500, { detail: "Server error" }) });
  view = renderPage();
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Could not load the inbox.",
  );
  view.unmount();
  queryClient.clear();

  let fails = true;
  stubFetch({
    [LIST]: () => json(200, page([HANDED])),
    // A read that failed: a 404 has words of its own, which a test of its
    // own holds.
    [detailOf(HANDED)]: () =>
      fails ? json(500, { detail: "Server error" }) : json(200, detail(HANDED)),
  });
  renderPage();
  await userEvent.click(
    await screen.findByRole("link", { name: HANDED.subject }),
  );
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Could not load the email.",
  );
  fails = false;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(
    await screen.findByText("Needs a person: no association is named"),
  ).toBeTruthy();
});

// Approve calls approve_proposal once, with the proposal's id, and the
// email and the list are fetched again.
test("approving calls the command once and shows the new status", async () => {
  let approved = false;
  const { calls, seen } = stubFetch({
    [LIST]: () =>
      json(
        200,
        page([approved ? { ...PROPOSED, status: "approved" } : PROPOSED]),
      ),
    [detailOf(PROPOSED)]: () =>
      json(
        200,
        detail(approved ? { ...PROPOSED, status: "approved" } : PROPOSED),
      ),
    [APPROVE]: () => {
      approved = true;
      return executed({
        proposal_id: proposal(2, "approved").id,
        status: "approved",
        result: {},
      });
    },
  });
  renderPage(staff("accountant"));
  await choose(PROPOSED);
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));

  // The status is Approved beside the list and in it, and nothing more is
  // offered.
  const pane = document.querySelector(".inbox-detail") as HTMLElement;
  await within(pane).findByText("Approved");
  expect(decisionButtons()).toEqual([]);
  expect(screen.queryByRole("alert")).toBeNull();
  const sent = await sentTo(calls, APPROVE_PATH);
  expect(sent.map((request) => request.payload)).toEqual([
    { proposal_id: proposal(2, "pending").id },
  ]);
  expect(sent[0]?.idempotency_key).toMatch(/^[0-9a-f-]{36}$/);
  const row = (
    await screen.findByRole("link", { name: PROPOSED.subject })
  ).closest("tr");
  expect(row?.textContent).toContain("Approved");
  expect(seen().filter((call) => call.startsWith("GET"))).toEqual([
    "GET /api/invoice-emails?limit=50",
    `GET /api/invoice-emails/${PROPOSED.id}`,
    `GET /api/invoice-emails/${PROPOSED.id}`,
    "GET /api/invoice-emails?limit=50",
  ]);
});

// While a decision is on its way both buttons are disabled, so a second
// click sends nothing; once the answer is in they can be used again.
test("a decision that is on its way cannot be sent twice", async () => {
  let answer: (response: Response) => void = () => {};
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([PROPOSED])),
    [detailOf(PROPOSED)]: () => json(200, detail(PROPOSED)),
    [APPROVE]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  renderPage(staff("manager"));
  await choose(PROPOSED);
  const approve = screen.getByRole("button", { name: "Approve" });
  const reject = screen.getByRole("button", { name: "Reject" });
  await userEvent.click(approve);

  await waitFor(() => expect(approve).toHaveProperty("disabled", true));
  expect(reject).toHaveProperty("disabled", true);
  await userEvent.click(approve);
  await userEvent.click(reject);
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);
  expect(screen.queryByLabelText("Reason")).toBeNull();

  answer(refusal(409, "period_closed"));
  expect((await screen.findByRole("alert")).textContent).toContain(
    "That month is closed.",
  );
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Approve" })).toHaveProperty(
      "disabled",
      false,
    ),
  );
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);
});

// The page itself refuses a second submission while the first is on its
// way, also one that does not come through a button.
test("a form submitted again while its request is on its way sends nothing", async () => {
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([PROPOSED])),
    [detailOf(PROPOSED)]: () => json(200, detail(PROPOSED)),
    [REJECT]: () => new Promise<Response>(() => {}),
  });
  renderPage(staff("manager"));
  await choose(PROPOSED);
  await userEvent.click(screen.getByRole("button", { name: "Reject" }));
  const record = screen.getByRole("button", { name: "Record rejection" });
  await userEvent.click(record);
  await waitFor(() => expect(record).toHaveProperty("disabled", true));

  const form = record.closest("form");
  expect(form).not.toBeNull();
  fireEvent.submit(form as HTMLFormElement);
  fireEvent.submit(form as HTMLFormElement);
  // A request leaves a moment after it is asked for: give one that should
  // not exist the time to show up.
  await new Promise((resolve) => setTimeout(resolve, 50));

  expect(await sentTo(calls, REJECT_PATH)).toHaveLength(1);
});

// Reject opens an optional Reason field and calls reject_proposal once,
// with the reason when one is given and without it when none is.
test("rejecting sends the reason only when one is given", async () => {
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([PROPOSED])),
    [detailOf(PROPOSED)]: () => json(200, detail(PROPOSED)),
    [REJECT]: () => refusal(409, "proposal_not_pending"),
  });
  renderPage(staff("manager"));
  await choose(PROPOSED);
  await userEvent.click(screen.getByRole("button", { name: "Reject" }));
  // The form replaces the two buttons, and Cancel brings them back.
  expect(decisionButtons()).toEqual([]);
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(decisionButtons()).toEqual(["Approve", "Reject"]);
  expect(await sentTo(calls, REJECT_PATH)).toEqual([]);

  await userEvent.click(screen.getByRole("button", { name: "Reject" }));
  const reason = screen.getByLabelText("Reason") as HTMLInputElement;
  expect(reason.required).toBe(false);
  await userEvent.click(
    screen.getByRole("button", { name: "Record rejection" }),
  );
  await screen.findByRole("alert");
  await userEvent.type(reason, "  Not our invoice ");
  await userEvent.click(
    screen.getByRole("button", { name: "Record rejection" }),
  );
  await expect
    .poll(async () => (await sentTo(calls, REJECT_PATH)).length)
    .toBe(2);
  const sent = await sentTo(calls, REJECT_PATH);
  const id = proposal(2, "pending").id;
  expect(sent.map((request) => request.payload)).toEqual([
    { proposal_id: id },
    { proposal_id: id, reason: "Not our invoice" },
  ]);
  // Another payload is another submission, with a key of its own.
  expect(sent[0]?.idempotency_key).not.toBe(sent[1]?.idempotency_key);
  expect(await sentTo(calls, APPROVE_PATH)).toEqual([]);
});

// The scope of a key is the user, the command and the proposal.
test("a retry shares its key, and another decision, proposal or user does not", async () => {
  const other = email(6, "proposed");
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([PROPOSED, other])),
    [detailOf(PROPOSED)]: () => json(200, detail(PROPOSED)),
    [detailOf(other)]: () => json(200, detail(other)),
    [APPROVE]: () => refusal(409, "period_closed"),
    [REJECT]: () => refusal(409, "period_closed"),
  });
  const approveOnce = async () => {
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));
    await screen.findByRole("alert");
  };
  let view = renderPage(staff("manager"));
  await choose(PROPOSED);
  await approveOnce();
  await approveOnce();
  await userEvent.click(screen.getByRole("button", { name: "Reject" }));
  await userEvent.click(
    screen.getByRole("button", { name: "Record rejection" }),
  );
  await expect
    .poll(async () => (await sentTo(calls, REJECT_PATH)).length)
    .toBe(1);
  await choose(other);
  await approveOnce();
  view.unmount();
  queryClient.clear();
  view = renderPage(staff("accountant"));
  await choose(PROPOSED);
  await approveOnce();

  const approvals = await sentTo(calls, APPROVE_PATH);
  const [first, retry, ofOther, byAnother] = approvals.map(
    (request) => request.idempotency_key,
  );
  const [rejection] = (await sentTo(calls, REJECT_PATH)).map(
    (request) => request.idempotency_key,
  );
  expect(approvals).toHaveLength(4);
  // The same decision sent again goes out under the key it had.
  expect(retry).toBe(first);
  // Rejecting the same proposal, approving another, and another user's
  // approval of the same one each have a key of their own.
  expect(new Set([first, rejection, ofOther, byAnother]).size).toBe(4);
});

// A request that ends with no answer: the result is not known, the email is
// fetched again, and nothing more is submitted until it has been.
test("after a lost answer nothing is sent until the email is fetched again", async () => {
  let emailFails = false;
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([PROPOSED])),
    [detailOf(PROPOSED)]: () =>
      emailFails ? json(500, { detail: "down" }) : json(200, detail(PROPOSED)),
    [APPROVE]: noAnswer,
    [REJECT]: noAnswer,
  });
  renderPage(staff("admin"));
  await choose(PROPOSED);

  // The email is fetched again and the proposal is still pending: the
  // person may decide again.
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The result is not known. The email has been fetched again.",
  );
  expect(
    (screen.getByRole("button", { name: "Approve" }) as HTMLButtonElement)
      .disabled,
  ).toBe(false);

  // The email cannot be fetched: both buttons stay disabled, and a click
  // on either sends nothing.
  emailFails = true;
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  await screen.findByText(
    "The result is not known. The email could not be fetched again.",
    { exact: false },
  );
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(2);
  for (const name of ["Approve", "Reject"]) {
    const button = screen.getByRole("button", { name }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    await userEvent.click(button);
  }
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(2);
  expect(await sentTo(calls, REJECT_PATH)).toHaveLength(0);

  // Once it has been fetched again, the person may go on.
  emailFails = false;
  await userEvent.click(
    screen.getByRole("button", { name: "Fetch the email again" }),
  );
  await screen.findByText(
    "The result is not known. The email has been fetched again.",
  );
  const approve = screen.getByRole("button", { name: "Approve" });
  expect((approve as HTMLButtonElement).disabled).toBe(false);
  await userEvent.click(approve);
  await expect
    .poll(async () => (await sentTo(calls, APPROVE_PATH)).length)
    .toBe(3);
  // The same decision, lost twice and sent a third time, keeps one key.
  const keys = (await sentTo(calls, APPROVE_PATH)).map(
    (request) => request.idempotency_key,
  );
  expect(new Set(keys).size).toBe(1);
});

// The associations page links to the inbox, and /invoices is a signed-in
// page.
test("from the associations the side navigation leads to the inbox at its route", async () => {
  // The associations page has no line of links of its own: the side
  // navigation has the inbox.
  const { seen } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/work/associations": () => json(200, { items: [] }),
    [LIST]: () => json(200, page([HANDED])),
  });
  renderAt("/associations", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("No associations yet");
  expect(main.querySelector("p.page-links")).toBeNull();
  expect(
    within(main).queryByRole("link", { name: "Invoice inbox" }),
  ).toBeNull();
  await userEvent.click(
    within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", {
      name: "Invoice inbox",
    }),
  );
  expect(
    await screen.findByRole("heading", { name: "Invoice inbox" }),
  ).toBeTruthy();
  expect(await screen.findByText("Invoice GW-1003")).toBeTruthy();
  // The page reached by the side navigation opens on the emails that are
  // not finished.
  expect(seen()).toContain("GET /api/invoice-emails?status=waiting&limit=50");
  // The inbox has no line of links under its title and no link to the
  // associations of its own: the side navigation has it, and leads there.
  const inbox = screen.getByRole("main");
  expect(inbox.querySelector("p.page-links")).toBeNull();
  expect(
    within(inbox).queryByRole("link", { name: "Associations" }),
  ).toBeNull();
  await userEvent.click(
    within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", {
      name: "Associations",
    }),
  );
  expect(
    await screen.findByRole("heading", { name: "Associations" }),
  ).toBeTruthy();
});

// Without a session, /invoices leads to sign-in like every signed-in page.
test("/invoices without a session renders sign-in", async () => {
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(401, { detail: "Unauthorized" }),
  });
  renderAt("/invoices", <App />);
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
});

// protects=U3-11: each choice of the inbox's Status reads as its state reads in the list and asks the server with the stored value, so that "To decide" finds the emails an agent proposed a coding for;
// fails_when=a choice reads as stored or as it read before, "To decide" asks with its words or with another state's value, or the choices stand in another order than the states;
// no_claim=the answers are stubbed; that the server gives each state its emails is the server's tests'.
test("each choice of Status reads its state's words and asks with the stored value", async () => {
  const { seen } = stubFetch({
    [LIST]: (request) =>
      json(
        200,
        page(
          new URL(request.url).searchParams.get("status") === "proposed"
            ? [PROPOSED]
            : [NEW, PROPOSED, HANDED, APPROVED, REJECTED],
        ),
      ),
  });
  renderPage();
  await screen.findByText("Invoice GW-1001");

  const select = screen.getByLabelText("Status") as HTMLSelectElement;
  expect(
    Array.from(select.options).map((option) => [option.text, option.value]),
  ).toEqual([
    ["Not finished", ""],
    ["New", "new"],
    ["To decide", "proposed"],
    ["Needs a person", "needs_person"],
    ["Approved", "approved"],
    ["Rejected", "rejected"],
    ["Recorded by hand", "recorded_by_hand"],
    ["Set aside", "set_aside"],
    ["All", "all"],
  ]);
  await userEvent.selectOptions(
    select,
    within(select).getByRole("option", { name: "To decide" }),
  );
  await waitFor(() =>
    expect(screen.getAllByRole("row").slice(1)).toHaveLength(1),
  );
  expect(seen()).toEqual([
    "GET /api/invoice-emails?limit=50",
    "GET /api/invoice-emails?status=proposed&limit=50",
  ]);
});

// --- What waits first (docs/specs/u4-what-waits-first.md) ----------------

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

/** The page at both of its routes, with the address beside it. */
function renderWithAddress(path: string, user: StaffUser | null = ADMIN) {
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

function address(): string | null {
  return screen.getByTestId("address").textContent;
}

/** The subject of each row of the list, with whether the row is marked. */
function listed() {
  return Array.from(document.querySelectorAll(".emails tbody tr")).map(
    (row) => {
      const link = row.querySelector("a");
      return [
        link?.textContent,
        link?.getAttribute("href"),
        row.className,
        link?.getAttribute("aria-current") ?? null,
      ];
    },
  );
}

// protects=U4-20: an invoice email has an address of its own: the open email is the one the address names, its row is marked, and a row's subject is a link that opens the email as a step of the browser's history;
// fails_when=at an email's address the page does not ask for that email or does not show it, as when the open email is kept in the page's memory; the open row is not `tr.chosen` or its link lacks `aria-current`; a row's subject is a button, or its link drops the list's filter or leads to the list; a row is marked where the list does not hold the open email; an id that names no email is shown as a failed read with "Try again"; or a read that failed for another reason loses its words or its "Try again";
// no_claim=requests are stubbed; that Back returns to where a person was is held in a browser.
test("an email is open at its own address, and its row is marked", async () => {
  const { seen } = stubFetch({
    [LIST]: (request) =>
      json(
        200,
        page(
          new URL(request.url).searchParams.get("status") === "approved"
            ? [APPROVED]
            : [PROPOSED, HANDED],
        ),
      ),
    [detailOf(PROPOSED)]: () => json(200, detail(PROPOSED)),
    [detailOf(HANDED)]: () => json(200, detail(HANDED)),
  });
  // Opened by its address alone: nothing is pressed.
  const first = renderWithAddress(`/invoices/${HANDED.id}`);
  expect(
    await screen.findByRole("heading", { name: HANDED.subject }),
  ).toBeTruthy();
  expect(
    await screen.findByText("Needs a person: no association is named"),
  ).toBeTruthy();
  expect(seen().sort()).toEqual(
    [
      "GET /api/invoice-emails?status=waiting&limit=50",
      `GET /api/invoice-emails/${HANDED.id}`,
    ].sort(),
  );
  // The open row is marked, and its link says it is the one shown.
  await screen.findByRole("link", { name: HANDED.subject });
  expect(listed()).toEqual([
    [PROPOSED.subject, `/invoices/${PROPOSED.id}`, "", null],
    [HANDED.subject, `/invoices/${HANDED.id}`, "chosen", "page"],
  ]);
  // A subject is a link and no button.
  expect(screen.queryByRole("button", { name: HANDED.subject })).toBeNull();
  expect(screen.getByRole("link", { name: PROPOSED.subject }).className).toBe(
    "row-link",
  );

  // Following a row's link changes the address and the open email.
  await userEvent.click(screen.getByRole("link", { name: PROPOSED.subject }));
  expect(
    await screen.findByRole("heading", { name: PROPOSED.subject }),
  ).toBeTruthy();
  expect(address()).toBe(`/invoices/${PROPOSED.id}`);
  expect(listed().map((row) => [row[2], row[3]])).toEqual([
    ["chosen", "page"],
    ["", null],
  ]);
  expect(seen().filter((call) => call.includes(PROPOSED.id))).toEqual([
    `GET /api/invoice-emails/${PROPOSED.id}`,
  ]);
  first.unmount();
  queryClient.clear();

  // With a filter in the address a row's link keeps it; and where the
  // list does not hold the open email, no row is marked.
  const second = renderWithAddress(`/invoices/${HANDED.id}?status=approved`);
  await screen.findByRole("heading", { name: HANDED.subject });
  await screen.findByRole("link", { name: APPROVED.subject });
  expect(listed()).toEqual([
    [APPROVED.subject, `/invoices/${APPROVED.id}?status=approved`, "", null],
  ]);
  expect(document.querySelectorAll("tr.chosen")).toHaveLength(0);
  // The one mark left is the tab's: Email is the page a person is on.
  expect(
    Array.from(
      document.querySelectorAll('[aria-current="page"]'),
      (one) => one.textContent,
    ),
  ).toEqual(["Email"]);
  second.unmount();
  queryClient.clear();

  // An id that names no email of the company: the pane says so, and offers
  // nothing to try again.
  const missing = "01960000-0000-7000-8000-00000000dead";
  let status = 404;
  stubFetch({
    [LIST]: () => json(200, page([HANDED])),
    [`GET ${LIST_PATH}/${missing}`]: () =>
      json(status, { detail: "not found" }),
  });
  const third = renderWithAddress(`/invoices/${missing}`);
  const pane = () => document.querySelector(".inbox-detail") as HTMLElement;
  expect(await screen.findByText("No such email.")).toBeTruthy();
  expect(pane().textContent).toBe("CloseNo such email.");
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  expect(document.querySelectorAll("tr.chosen")).toHaveLength(0);
  third.unmount();
  queryClient.clear();

  // Any other failed read says what it said, with "Try again".
  status = 500;
  renderWithAddress(`/invoices/${missing}`);
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the email. Try again");
  expect(within(alert).getByRole("button", { name: "Try again" })).toBeTruthy();
  expect(screen.queryByText("No such email.")).toBeNull();
});

// protects=U4-21: the inbox opens on the emails that are not finished, with the choice in the address: none for "Not finished", a state's stored value, and `all` for every email;
// fails_when=with no status in the address the list is asked with no status or with another, Status does not show "Not finished", the nine choices stand in another order or hold other values, a state asks with another value than its stored one or "All" asks with a status, `?status=waiting` or a value that names no choice is not read as none, changing the choice closes the open email, an empty list under "Not finished" does not say "No email waits." with a link to every email, or an empty list under another choice says so too;
// no_claim=requests are stubbed; that `status=waiting` lists the emails that are not finished is held by the server's tests.
test("the inbox opens on the emails that are not finished, and keeps its choice in the address", async () => {
  const { seen } = stubFetch({
    [LIST]: () => json(200, page([HANDED])),
    [detailOf(HANDED)]: () => json(200, detail(HANDED)),
  });
  // An email is open while the choice changes: it stays open.
  const first = renderWithAddress(`/invoices/${HANDED.id}`);
  await screen.findByRole("heading", { name: HANDED.subject });
  const select = screen.getByLabelText("Status") as HTMLSelectElement;
  expect(select.selectedOptions[0]?.text).toBe("Not finished");
  expect(select.value).toBe("");
  // The nine choices, in order, each with what the address holds for it.
  const choices: [string, string, string][] = [
    ["Not finished", "", "status=waiting&"],
    ["New", "new", "status=new&"],
    ["To decide", "proposed", "status=proposed&"],
    ["Needs a person", "needs_person", "status=needs_person&"],
    ["Approved", "approved", "status=approved&"],
    ["Rejected", "rejected", "status=rejected&"],
    ["Recorded by hand", "recorded_by_hand", "status=recorded_by_hand&"],
    ["Set aside", "set_aside", "status=set_aside&"],
    ["All", "all", ""],
  ];
  expect(
    Array.from(select.options).map((option) => [option.text, option.value]),
  ).toEqual(choices.map(([text, value]) => [text, value]));
  expect(select.textContent).not.toMatch(/Open|Waiting/);

  // Each choice asks with its own value, the last with no status, and the
  // address holds the choice and still names the email.
  const lists = () =>
    seen().filter((call) => call.startsWith(`GET ${LIST_PATH}?`));
  expect(lists()).toEqual(["GET /api/invoice-emails?status=waiting&limit=50"]);
  // The eight after the first, and then the first again.
  for (const [text, value, asked] of [
    ...choices.slice(1),
    ...choices.slice(0, 1),
  ]) {
    await userEvent.selectOptions(
      select,
      within(select).getByRole("option", { name: text }),
    );
    await waitFor(() =>
      expect(address()).toBe(
        `/invoices/${HANDED.id}${value === "" ? "" : `?status=${value}`}`,
      ),
    );
    await waitFor(() =>
      expect(lists().at(-1)).toBe(`GET /api/invoice-emails?${asked}limit=50`),
    );
    // The open email is still open, and was not asked for again.
    expect(screen.getByRole("heading", { name: HANDED.subject })).toBeTruthy();
    expect(select.selectedOptions[0]?.text).toBe(text);
  }
  expect(seen().filter((call) => call.includes(HANDED.id))).toHaveLength(1);
  first.unmount();
  queryClient.clear();

  // What an address's `?status=` is read as: a state's value and `all`
  // are the choices they name, and any other value, `waiting` among them,
  // is none.
  for (const [search, shown, asked] of [
    ["", "Not finished", "status=waiting&"],
    ["?status=all", "All", ""],
    ["?status=approved", "Approved", "status=approved&"],
    ["?status=waiting", "Not finished", "status=waiting&"],
    ["?status=pending", "Not finished", "status=waiting&"],
    ["?status=Approved", "Not finished", "status=waiting&"],
  ] as const) {
    const stub = stubFetch({ [LIST]: () => json(200, page([HANDED])) });
    const view = renderWithAddress(`/invoices${search}`);
    await screen.findByText(HANDED.subject);
    expect(
      (screen.getByLabelText("Status") as HTMLSelectElement).selectedOptions[0]
        ?.text,
      search,
    ).toBe(shown);
    expect(stub.seen(), search).toEqual([
      `GET /api/invoice-emails?${asked}limit=50`,
    ]);
    view.unmount();
    queryClient.clear();
  }

  // An empty list under "Not finished": nothing waits, and a link leads to
  // every email. Under "All" the words are those of before.
  stubFetch({ [LIST]: () => json(200, page([])) });
  const empty = renderWithAddress("/invoices");
  const none = await screen.findByText("No email waits.", { exact: false });
  expect(none.textContent).toBe("No email waits. Show all emails");
  const all = within(none).getByRole("link", { name: "Show all emails" });
  expect(all.getAttribute("href")).toBe("/invoices?status=all");
  expect(screen.queryByText("No emails to show.")).toBeNull();
  await userEvent.click(all);
  expect(await screen.findByText("No emails to show.")).toBeTruthy();
  expect(screen.queryByText("No email waits.", { exact: false })).toBeNull();
  expect(address()).toBe("/invoices?status=all");
  empty.unmount();
  queryClient.clear();
  stubFetch({ [LIST]: () => json(200, page([])) });
  renderWithAddress("/invoices?status=rejected");
  expect(await screen.findByText("No emails to show.")).toBeTruthy();
});

// protects=U4-22: the list stands alone until a person opens an email: the page draws no pane and asks for no email the address does not name, and an open email's pane begins with the way back to the list; after a decision the pane says what became of the email, though it has left the list;
// fails_when=a pane is drawn with no email in the address, an email is asked for or opened unasked, as the first that waits, the pane does not begin with the link "Close" or that link drops the filter or keeps the email, the list is not asked again after an approval, the approved email is still a row under "Not finished", or the pane does not show "Approved" in its green pill;
// no_claim=requests are stubbed: the list under `status=waiting` answers without the email once it is approved, as the server does.
test("the pane stands only while an email is open, and says what became of a decided one", async () => {
  let approved = false;
  const { calls, seen } = stubFetch({
    [LIST]: (request) => {
      const status = new URL(request.url).searchParams.get("status");
      const decided = { ...PROPOSED, status: "approved" as const };
      if (status === "waiting") {
        // Not finished: the approved email is no row of it.
        return json(200, page(approved ? [HANDED] : [PROPOSED, HANDED]));
      }
      return json(200, page([approved ? decided : PROPOSED, HANDED]));
    },
    [detailOf(PROPOSED)]: () =>
      json(
        200,
        detail(approved ? { ...PROPOSED, status: "approved" } : PROPOSED),
      ),
    [APPROVE]: () => {
      approved = true;
      return executed({
        proposal_id: proposal(2, "approved").id,
        status: "approved",
        result: {},
      });
    },
  });
  renderWithAddress("/invoices", staff("manager"));
  await screen.findByRole("link", { name: PROPOSED.subject });

  // The list holds an email that is "To decide", and nothing is opened:
  // no pane, no words in its place, and no request for an email.
  expect(listed()).toHaveLength(2);
  expect(document.querySelector(".inbox-detail")).toBeNull();
  expect(document.querySelector(".inbox")?.children).toHaveLength(1);
  expect(screen.queryByText(/Choose an email/)).toBeNull();
  expect(screen.queryByRole("link", { name: "Close" })).toBeNull();
  expect(seen()).toEqual(["GET /api/invoice-emails?status=waiting&limit=50"]);

  // Opened: the pane stands after the list in the page, and begins with
  // "Close".
  await userEvent.click(screen.getByRole("link", { name: PROPOSED.subject }));
  await screen.findByRole("heading", { name: PROPOSED.subject });
  const inbox = document.querySelector(".inbox") as HTMLElement;
  expect(Array.from(inbox.children).map((part) => part.className)).toEqual([
    "inbox-list",
    "inbox-detail",
  ]);
  const pane = document.querySelector(".inbox-detail") as HTMLElement;
  const close = within(pane).getByRole("link", { name: "Close" });
  expect(pane.firstElementChild?.contains(close)).toBe(true);
  expect(pane.firstElementChild?.className).toBe("pane-head");
  // The link stands in a paragraph with a class of its own, which is no
  // line of links under a title.
  expect(close.parentElement?.tagName).toBe("P");
  expect(close.parentElement?.className).toBe("pane-close");
  expect(pane.querySelector(".page-links")).toBeNull();
  expect(pane.textContent?.startsWith("Close")).toBe(true);
  expect(close.getAttribute("href")).toBe("/invoices");

  // Approved under "Not finished": the list is asked again and no longer
  // holds the email; the pane still shows it, as "Approved" on green.
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  const status = await within(pane).findByText("Approved");
  expect(status.className).toBe("pill green");
  await waitFor(() =>
    expect(listed().map((row) => row[0])).toEqual([HANDED.subject]),
  );
  expect(document.querySelectorAll("tr.chosen")).toHaveLength(0);
  expect(screen.getByRole("heading", { name: PROPOSED.subject })).toBeTruthy();
  expect(decisionButtons()).toEqual([]);
  expect(address()).toBe(`/invoices/${PROPOSED.id}`);
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);
  expect(seen().filter((call) => call.startsWith(`GET ${LIST_PATH}?`))).toEqual(
    [
      "GET /api/invoice-emails?status=waiting&limit=50",
      "GET /api/invoice-emails?status=waiting&limit=50",
    ],
  );

  // "Close" leads to the list alone.
  await userEvent.click(close);
  await waitFor(() =>
    expect(document.querySelector(".inbox-detail")).toBeNull(),
  );
  expect(address()).toBe("/invoices");
  expect(seen().filter((call) => call.includes(PROPOSED.id))).toHaveLength(2);

  // With a filter in the address "Close" keeps it.
  queryClient.clear();
  await userEvent.selectOptions(
    screen.getByLabelText("Status"),
    within(screen.getByLabelText("Status")).getByRole("option", {
      name: "All",
    }),
  );
  await userEvent.click(
    await screen.findByRole("link", { name: PROPOSED.subject }),
  );
  await screen.findByRole("heading", { name: PROPOSED.subject });
  expect(address()).toBe(`/invoices/${PROPOSED.id}?status=all`);
  expect(
    within(document.querySelector(".inbox-detail") as HTMLElement)
      .getByRole("link", { name: "Close" })
      .getAttribute("href"),
  ).toBe("/invoices?status=all");
});

// --- Rows that name the thing (docs/specs/u5-rows-that-name-the-thing.md) ---

/** The row of the list that holds the email of that id, by its link. */
function rowOf(item: Email): HTMLTableRowElement {
  const link = document.querySelector(
    `table.emails a[href^="/invoices/${item.id}"]`,
  );
  const row = link?.closest("tr");
  if (!row) {
    throw new Error(`no row for ${item.subject}`);
  }
  return row;
}

// protects=U5-15: a row of the inbox says what an approver needs without the email being opened: the association, the vendor and the amount the agent found, or under the subject the reason it stopped, as the server sent them and as text;
// fails_when=the headings are not the seven in order; a proposed, an approved or a rejected email's row lacks its association, its vendor or "1,250.00", or the amount stands in a cell that is not of the class `number`; an email that needs a person has a word in one of the three cells, has no `p.row-reason` under its subject's link or another text in it than the stored reason, character for character, as when its first letter is made a capital; a reason that holds markup is set as HTML; a new email's row holds a reason or a word in one of the three cells; a row writes "Needs a person:" or says "Needs a person" anywhere but in its pill; the list is asked otherwise than it was; or a row's link, its mark or the pane changed;
// no_claim=requests are stubbed: that the server sends the four names by its rows is held by the server's tests; how the row looks is judged from the photographs.
test("a row of the inbox says what the agent found, or why it stopped", async () => {
  const planted = "<script>alert(1)</script>";
  const marked: Email = { ...email(6, "needs_person"), reason: planted };
  const { seen } = stubFetch({
    [LIST]: () =>
      json(200, page([NEW, PROPOSED, HANDED, marked, APPROVED, REJECTED])),
    [detailOf(HANDED)]: () => json(200, detail(HANDED)),
  });
  // As the page opens: with no status in the address.
  renderWithAddress("/invoices", staff("read_only"));
  await screen.findByRole("link", { name: NEW.subject });

  // The seven headings, in order; the amount's is set as its cells are.
  const headers = screen.getAllByRole("columnheader");
  expect(headers.map((header) => header.textContent)).toEqual([
    "Received",
    "From",
    "Subject",
    "Association",
    "Vendor",
    "Amount",
    "Status",
  ]);
  expect(headers.map((header) => header.className)).toEqual([
    "",
    "",
    "",
    "",
    "",
    "number",
    "",
  ]);

  const cellsOf = (item: Email) =>
    Array.from(rowOf(item).querySelectorAll("td"));
  // What the agent found, for an email whose coding names a proposal,
  // whatever became of the proposal: three texts, the amount in a cell of
  // the class `number`, and no reason.
  for (const item of [PROPOSED, APPROVED, REJECTED]) {
    const cells = cellsOf(item);
    expect(cells).toHaveLength(7);
    expect(
      cells.slice(3, 6).map((cell) => cell.textContent),
      item.status,
    ).toEqual(["Abbott Townhomes", "Greenway Lawn Care", "1,250.00"]);
    expect(cells[5]?.className, item.status).toBe("number");
    // Text, and nothing around it.
    for (const cell of cells.slice(3, 6)) {
      expect(cell.children, item.status).toHaveLength(0);
    }
    expect(rowOf(item).querySelector(".row-reason"), item.status).toBeNull();
  }

  // Why the agent stopped, for an email that needs a person: three empty
  // cells, and under the subject's link the reason, in an element of its
  // own, the stored text character for character.
  const handed = cellsOf(HANDED);
  for (const cell of handed.slice(3, 6)) {
    expect(cell.childNodes).toHaveLength(0);
  }
  expect(handed[5]?.className).toBe("number");
  const subject = handed[2] as HTMLElement;
  expect(Array.from(subject.children).map((part) => part.tagName)).toEqual([
    "A",
    "P",
  ]);
  const reason = subject.querySelector("p.row-reason");
  expect(reason?.textContent).toBe("no association is named");
  expect(reason?.children).toHaveLength(0);
  expect(subject.querySelector("a")?.textContent).toBe(HANDED.subject);
  // The pill says "Needs a person", and the row says it nowhere else: no
  // "Needs a person:" stands before the reason.
  expect(rowOf(HANDED).textContent).not.toContain("Needs a person:");
  expect(rowOf(HANDED).textContent?.split("Needs a person")).toHaveLength(2);
  expect(rowOf(HANDED).querySelector(".pill")?.textContent).toBe(
    "Needs a person",
  );
  expect(handed[6]?.textContent).toBe("Needs a person");

  // A reason that holds markup is shown as those characters.
  const shown = rowOf(marked).querySelector("p.row-reason");
  expect(shown?.textContent).toBe(planted);
  expect(shown?.children).toHaveLength(0);
  expect(document.querySelector("table.emails script")).toBeNull();

  // A new email: its day, its sender, its subject and its pill, as before.
  const fresh = cellsOf(NEW);
  expect(fresh.map((cell) => cell.textContent)).toEqual([
    "Mar 10, 2025",
    NEW.from_address,
    NEW.subject,
    "",
    "",
    "",
    "New",
  ]);
  for (const cell of fresh.slice(3, 6)) {
    expect(cell.childNodes).toHaveLength(0);
  }
  expect(rowOf(NEW).querySelector(".row-reason")).toBeNull();
  expect(document.querySelectorAll("p.row-reason")).toHaveLength(2);

  // The list was asked as it was, once.
  expect(seen()).toEqual(["GET /api/invoice-emails?status=waiting&limit=50"]);

  // A row's link, its mark and the pane are as they were: the link opens
  // the email at its address, the open row is marked and keeps its reason,
  // and the pane says the reason in its own sentence.
  expect(subject.querySelector("a")?.getAttribute("href")).toBe(
    `/invoices/${HANDED.id}`,
  );
  expect(subject.querySelector("a")?.className).toBe("row-link");
  await userEvent.click(screen.getByRole("link", { name: HANDED.subject }));
  await screen.findByRole("heading", { name: HANDED.subject });
  expect(address()).toBe(`/invoices/${HANDED.id}`);
  expect(rowOf(HANDED).className).toBe("chosen");
  expect(rowOf(HANDED).querySelector("a")?.getAttribute("aria-current")).toBe(
    "page",
  );
  expect(rowOf(HANDED).querySelector("p.row-reason")?.textContent).toBe(
    "no association is named",
  );
  const pane = document.querySelector(".inbox-detail") as HTMLElement;
  expect(
    within(pane).getByText("Needs a person: no association is named").className,
  ).toBe("needs-person");
  expect(pane.querySelector(".row-reason")).toBeNull();
  expect(seen()).toEqual([
    "GET /api/invoice-emails?status=waiting&limit=50",
    `GET /api/invoice-emails/${HANDED.id}`,
  ]);
});

// protects=U5-21: the counts beside the side links follow a decision made in the inbox: after an approval and after a rejection was carried out, and after a decision whose answer never came, the page invalidates the key the counts are kept under, once its own list was asked again;
// fails_when=the key is not invalidated after an approval or a rejection that was carried out, is invalidated before the list was asked again, or is invalidated when a decision was refused, when the form of a rejection was opened and cancelled, or when the page was only read;
// no_claim=requests are stubbed and no shell is drawn, so nothing is asked for the counts: that the shell asks its reading again when the key is invalidated is held by the shell's test; the page of an email that was approved elsewhere is not looked at.
test("a decision that was carried out says that what waits has changed, and a refused one does not", async () => {
  const stale = () => queryClient.getQueryState(WAITING_KEY)?.isInvalidated;
  const lists = (requests: string[]) =>
    requests.filter((call) => call.startsWith(`GET ${LIST_PATH}?`));
  const pane = () => document.querySelector(".inbox-detail") as HTMLElement;

  // Carried out: an approval, and then a rejection.
  for (const decision of ["approve", "reject"] as const) {
    let decided = false;
    const now = (): Email =>
      decided
        ? {
            ...PROPOSED,
            status: decision === "approve" ? "approved" : "rejected",
          }
        : PROPOSED;
    const { calls, seen } = stubFetch({
      [LIST]: () => json(200, page([now()])),
      [detailOf(PROPOSED)]: () => json(200, detail(now())),
      [APPROVE]: () => {
        decided = true;
        return executed({
          proposal_id: proposal(2, "approved").id,
          status: "approved",
          result: {},
        });
      },
      [REJECT]: () => {
        decided = true;
        return executed({
          proposal_id: proposal(2, "rejected").id,
          status: "rejected",
        });
      },
    });
    const view = renderPage(staff("manager"));
    queryClient.setQueryData(WAITING_KEY, {
      work: 3,
      invoice_emails: 2,
      questionnaires: 1,
    });
    // How many times the list had been asked when the key was invalidated.
    const listsWhenStale: number[] = [];
    const unsubscribe = queryClient.getQueryCache().subscribe((event) => {
      if (
        event.query.queryKey[0] === WAITING_KEY[0] &&
        event.query.state.isInvalidated &&
        listsWhenStale.length === 0
      ) {
        listsWhenStale.push(lists(seen()).length);
      }
    });
    await choose(PROPOSED);
    // Reading the list and an email changes nothing that waits.
    expect(stale(), decision).toBe(false);

    if (decision === "approve") {
      await userEvent.click(screen.getByRole("button", { name: "Approve" }));
      await within(pane()).findByText("Approved");
    } else {
      // The form of a rejection, opened and cancelled, sends nothing.
      await userEvent.click(screen.getByRole("button", { name: "Reject" }));
      await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
      expect(stale(), "cancelled").toBe(false);
      expect(await sentTo(calls, REJECT_PATH)).toHaveLength(0);
      await userEvent.click(screen.getByRole("button", { name: "Reject" }));
      await userEvent.click(
        screen.getByRole("button", { name: "Record rejection" }),
      );
      await within(pane()).findByText("Rejected");
    }
    await waitFor(() => expect(stale(), decision).toBe(true));
    // The page's own list was asked again first: it had been asked twice
    // when the key was invalidated, and has not been asked since.
    expect(listsWhenStale, decision).toEqual([2]);
    expect(lists(seen()), decision).toHaveLength(2);
    unsubscribe();
    expect(
      await sentTo(calls, decision === "approve" ? APPROVE_PATH : REJECT_PATH),
    ).toHaveLength(1);
    // Nothing was asked for the counts: no shell is drawn here.
    expect(calls.map((request) => new URL(request.url).pathname)).not.toContain(
      "/api/work/waiting",
    );
    view.unmount();
    queryClient.clear();
  }

  // Refused: the email and the list are asked again, as before, and the
  // counts are left as they are.
  for (const decision of ["approve", "reject"] as const) {
    const { calls, seen } = stubFetch({
      [LIST]: () => json(200, page([PROPOSED])),
      [detailOf(PROPOSED)]: () => json(200, detail(PROPOSED)),
      [APPROVE]: () => refusal(409, "period_closed"),
      [REJECT]: () => refusal(403, "forbidden"),
    });
    const view = renderPage(staff("accountant"));
    queryClient.setQueryData(WAITING_KEY, {
      work: 3,
      invoice_emails: 2,
      questionnaires: 1,
    });
    await choose(PROPOSED);
    if (decision === "approve") {
      await userEvent.click(screen.getByRole("button", { name: "Approve" }));
    } else {
      await userEvent.click(screen.getByRole("button", { name: "Reject" }));
      await userEvent.click(
        screen.getByRole("button", { name: "Record rejection" }),
      );
    }
    await screen.findByRole("alert");
    // The decision has ended: its buttons can be pressed again.
    const again = decision === "approve" ? "Approve" : "Record rejection";
    await waitFor(() =>
      expect(screen.getByRole("button", { name: again })).toHaveProperty(
        "disabled",
        false,
      ),
    );
    expect(lists(seen()), decision).toHaveLength(2);
    expect(
      await sentTo(calls, decision === "approve" ? APPROVE_PATH : REJECT_PATH),
    ).toHaveLength(1);
    expect(stale(), decision).toBe(false);
    view.unmount();
    queryClient.clear();
  }

  // No answer came: the approval may have been carried out, so the counts
  // are asked again as the email and the list are.
  stubFetch({
    [LIST]: () => json(200, page([PROPOSED])),
    [detailOf(PROPOSED)]: () => json(200, detail(PROPOSED)),
    [APPROVE]: noAnswer,
  });
  renderPage(staff("manager"));
  queryClient.setQueryData(WAITING_KEY, {
    work: 3,
    invoice_emails: 2,
    questionnaires: 1,
  });
  await choose(PROPOSED);
  expect(stale()).toBe(false);
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The result is not known. The email has been fetched again.",
  );
  await waitFor(() => expect(stale()).toBe(true));
});

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { expect, test } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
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
  return {
    ...item,
    body,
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

const NEW = email(1, "new");
const PROPOSED = email(2, "proposed");
const HANDED = email(3, "needs_person");
const APPROVED = email(4, "approved");
const REJECTED = email(5, "rejected");

function page(items: Email[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

function detailOf(item: Email) {
  return `GET ${LIST_PATH}/${item.id}`;
}

/** The page as a signed-in user sees it: the session App fills is set. */
function renderPage(user: StaffUser | null = ADMIN, path = "/invoices") {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <Routes>
      <Route path="/invoices" element={<InvoiceInbox />} />
    </Routes>,
  );
}

async function choose(item: Email) {
  await userEvent.click(
    await screen.findByRole("button", { name: item.subject }),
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
  ).toEqual(["Received", "From", "Subject", "Status"]);
  expect(texts()).toEqual([
    ["Mar 10, 2025", NEW.from_address, "Invoice GW-1001", "New"],
    ["Mar 10, 2025", NEW.from_address, "Invoice GW-1002", "To decide"],
    ["Mar 10, 2025", NEW.from_address, "Invoice GW-1003", "Needs a person"],
  ]);
  expect(screen.getByText("Choose an email to see it here.")).toBeTruthy();

  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  expect(await screen.findByText("Invoice GW-1005")).toBeTruthy();
  expect(texts().map((row) => row[3])).toEqual([
    "New",
    "To decide",
    "Needs a person",
    "Approved",
    "Rejected",
  ]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();

  const select = screen.getByLabelText("Status") as HTMLSelectElement;
  expect(Array.from(select.options).map((option) => option.text)).toEqual([
    "All",
    "New",
    "To decide",
    "Needs a person",
    "Approved",
    "Rejected",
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
  renderPage(ADMIN, "/invoices?status=pending");
  await screen.findByText("Invoice GW-1004");
  expect(seen()).toEqual([
    "GET /api/invoice-emails?status=approved&limit=50",
    "GET /api/invoice-emails?limit=50",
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
  await userEvent.click(
    screen.getByRole("button", { name: "Invoice GW-1001" }),
  );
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
    [detailOf(HANDED)]: () =>
      fails ? json(404, { detail: "not found" }) : json(200, detail(HANDED)),
  });
  renderPage();
  await userEvent.click(
    await screen.findByRole("button", { name: HANDED.subject }),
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
    await screen.findByRole("button", { name: PROPOSED.subject })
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
  expect(seen()).toContain("GET /api/invoice-emails?limit=50");
  await userEvent.click(
    within(screen.getByRole("main")).getByRole("link", {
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
    ["All", ""],
    ["New", "new"],
    ["To decide", "proposed"],
    ["Needs a person", "needs_person"],
    ["Approved", "approved"],
    ["Rejected", "rejected"],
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

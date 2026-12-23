// The check of a bill the Invoice agent read
// (docs/specs/a1-agent-track-record.md), on the inbox's page. The server is
// stubbed by one email that changes as the commands are sent, so that what
// the page does next follows what it reads and not what it remembers.
import {
  act,
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";

type Schemas = components["schemas"];
type Email = Schemas["InvoiceEmailOut"];
type Detail = Schemas["InvoiceEmailDetailOut"];
type Check = Schemas["InvoiceCheckOut"];
type Ruling = Schemas["InvoiceRulingOut"];
type CheckPayload = Schemas["CheckInvoiceCodingPayload"];

const id = (number: number) =>
  `01960000-0000-7000-8000-${String(number).padStart(12, "0")}`;
const EMAIL = id(1);
const ABBOTT = { id: id(11), name: "Abbott Townhomes" };
const BAKER = { id: id(12), name: "Baker Court" };
const GREENWAY = { id: id(21), name: "Greenway Lawn Care" };
const RIVER = { id: id(22), name: "River Pools" };
const AT = "2026-12-22T09:10:00.000000Z";

const OPTIONS: Schemas["BillOptionsOut"] = {
  associations: [
    {
      ...ABBOTT,
      funds: [
        {
          code: "operating",
          name: "Operating fund",
          accounts: [
            { id: id(31), code: "6100", name: "Landscaping" },
            { id: id(32), code: "6200", name: "Water" },
          ],
        },
        {
          code: "reserve",
          name: "Reserve fund",
          accounts: [{ id: id(33), code: "7100", name: "Roofs" }],
        },
      ],
    },
    {
      ...BAKER,
      // One account alone: the page does not choose it for the person.
      funds: [
        {
          code: "operating",
          name: "Operating fund",
          accounts: [{ id: id(34), code: "6100", name: "Landscaping" }],
        },
      ],
    },
  ],
  vendors: [GREENWAY, RIVER].map((vendor) => ({ ...vendor, standing: null })),
  default_terms_days: 30,
};

const BODY =
  "Bill to: Abbott Townhomes\nInvoice number: CHECK-0003\nAmount due: $1,250.00\nCorrection: the amount due is $1,050.00, not $1,250.00.";

/** What the agent wrote. The words that are in it and in no other answer
 * are what the page may not say before the check. */
const PROPOSAL: Schemas["InvoiceProposalOut"] = {
  id: id(41),
  status: "pending",
  proposed_by: { agent_id: id(42), name: "Invoice agent" },
  association: ABBOTT,
  vendor: GREENWAY,
  account: { code: "6100", name: "Landscaping" },
  fund: { code: "operating", name: "Operating fund" },
  invoice_number: "CHECK-0003",
  invoice_date: "2025-03-10",
  amount_cents: 125000,
  description: "Zzyzx spring cleanup",
};

const COVERED: Detail = {
  id: EMAIL,
  received_date: "2025-03-10",
  from_address: "billing@example.com",
  subject: "Corrected invoice",
  status: "proposed",
  body: BODY,
  coding: {
    outcome: "proposed",
    reason: null,
    model: "stand-in",
    coded_at: AT,
    proposal: null,
  },
  bill_key: `invoice-inbox:bill:${EMAIL}`,
  handling: null,
  unlinked_bill: null,
  duplicate_details: [],
  to_check: true,
  check_state: "to_check",
  check: null,
  mistake: null,
  can_report_mistake: false,
  books_differ: null,
};

const ENTERED: NonNullable<Check["bill"]> = {
  association: ABBOTT,
  vendor: GREENWAY,
  account: { id: id(31), code: "6100", name: "Landscaping" },
  fund: { code: "operating", name: "Operating fund" },
  invoice_number: "CHECK-0003",
  invoice_date: "2025-03-10",
  amount_cents: 105000,
};

function person(number: number, given: Partial<StaffUser> = {}): StaffUser {
  return {
    ...ADMIN,
    id: id(100 + number),
    label: `person${number}@example.com`,
    email: `person${number}@example.com`,
    role: "manager",
    ...given,
  };
}
const FIRST = person(1);
const SECOND = person(2);

function check(given: Partial<Check> = {}): Check {
  return {
    id: id(51),
    by_id: FIRST.id,
    by: FIRST.label,
    at: AT,
    not_a_bill: false,
    bill: ENTERED,
    differs: ["amount"],
    rulings: [],
    ruling_key: `invoice-check:${id(51)}:ruling:1`,
    ...given,
  };
}

function ruling(
  number: 1 | 2,
  verdict: Ruling["verdict"],
  by: StaffUser,
  counts = true,
): Ruling {
  return {
    id: id(60 + number),
    number,
    verdict,
    by_id: by.id,
    by: by.label,
    at: AT,
    counts,
  };
}

/** The email once it is checked: the agent's answer is then read. */
function checked(
  given: Partial<Detail> = {},
  status: Schemas["InvoiceProposalOut"]["status"] = "pending",
): Detail {
  return {
    ...COVERED,
    coding: {
      outcome: "proposed",
      reason: null,
      model: "stand-in",
      coded_at: AT,
      proposal: { ...PROPOSAL, status },
    },
    to_check: false,
    check_state: "to_settle",
    check: check(),
    ...given,
  };
}

const WRONG_ONCE = {
  check_state: "wrong" as const,
  check: check({
    rulings: [ruling(1, "agent_wrong", FIRST)],
    ruling_key: `invoice-check:${id(51)}:ruling:2`,
  }),
};

function row(detail: Detail): Email {
  const written = detail.to_check ? null : detail.coding?.proposal;
  return {
    id: detail.id,
    received_date: detail.received_date,
    from_address: detail.from_address,
    subject: detail.subject,
    status: detail.status,
    // The rule of the server: a covered email's row holds nothing of it.
    association: written?.association ?? null,
    vendor: written?.vendor ?? null,
    amount_cents: written?.amount_cents ?? null,
    reason: null,
    to_check: detail.to_check,
    possible_duplicates: [],
  };
}

type Sent = { command: string; key: string; payload: Record<string, unknown> };
type Reply = Response | ((sent: Sent) => Response | Promise<Response>);

const done = (result: unknown = {}) =>
  json(200, { outcome: "executed", audit_id: id(90), result });
const refused = (status: number, code: string, detail = code) =>
  json(status, {
    outcome: "rejected_invalid",
    error_code: code,
    detail,
    audit_id: id(91),
  });

/** An answer that is held back until the test lets it go. */
function held(answer: () => Response) {
  let go = () => {};
  const waits = new Promise<void>((resolve) => {
    go = resolve;
  });
  return {
    reply: async () => {
      await waits;
      return answer();
    },
    go: () => go(),
  };
}

/** The app at the open email, for a person, with `state.email` as the
 * server's email and `answers` to the commands that may be sent. While
 * `state.down` is set the email cannot be read. `other` is a second email,
 * which the first leads to where it is a possible duplicate. */
function open(
  email: Detail,
  user: StaffUser,
  answers: Record<string, Reply> = {},
  path = `/invoices/${EMAIL}`,
  other: Detail | null = null,
) {
  const state = { email, down: false, options: OPTIONS };
  const sent: Sent[] = [];
  queryClient.setQueryData(SESSION_KEY, user);
  const command = (name: string) => async (request: Request) => {
    const body = (await request.json()) as {
      idempotency_key: string;
      payload: Record<string, unknown>;
    };
    const call = {
      command: name,
      key: body.idempotency_key,
      payload: body.payload,
    };
    sent.push(call);
    const answer = answers[name];
    if (answer === undefined) {
      throw new Error(`unexpected command: ${name}`);
    }
    return typeof answer === "function" ? answer(call) : answer.clone();
  };
  const fetched = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, user),
    "GET /api/invoice-emails": () =>
      json(200, { items: [row(state.email)], next_cursor: null }),
    [`GET /api/invoice-emails/${EMAIL}`]: () =>
      state.down ? json(500, {}) : json(200, state.email),
    ...(other === null
      ? {}
      : { [`GET /api/invoice-emails/${other.id}`]: () => json(200, other) }),
    "GET /api/bill-options": () => json(200, state.options),
    ...Object.fromEntries(
      [
        "check_invoice_coding",
        "settle_invoice_check",
        "report_invoice_mistake",
        "approve_proposal",
        "reject_proposal",
        "record_vendor_invoice",
        "mark_email_recorded",
      ].map((name) => [`POST /api/commands/${name}`, command(name)]),
    ),
  });
  renderAt(path, <App />);
  return { state, sent, fetched };
}

const main = () => screen.findByRole("main");
const button = (name: string) => screen.getByRole("button", { name });
const press = (name: string) => userEvent.click(button(name));
const field = (name: string) =>
  screen.getByLabelText(name) as HTMLInputElement | HTMLSelectElement;

async function enter(amount = "1,050.00") {
  await userEvent.type(await screen.findByLabelText("Vendor"), GREENWAY.name);
  await userEvent.type(field("Invoice number"), "CHECK-0003");
  fireEvent.change(field("Invoice date"), { target: { value: "2025-03-10" } });
  await userEvent.type(field("Amount"), amount);
  await userEvent.selectOptions(field("Association"), ABBOTT.name);
  await userEvent.selectOptions(field("Account"), "6100 Landscaping");
}

/** Everything a person or a program can read of the page: its texts, and
 * the values of its attributes and its fields. */
function everything(): string {
  const parts: string[] = [document.title, document.body.textContent ?? ""];
  for (const element of document.querySelectorAll("*")) {
    for (const attribute of element.attributes) {
      parts.push(attribute.value);
    }
    if ("value" in element && typeof element.value === "string") {
      parts.push(element.value);
    }
  }
  return parts.join("\n");
}

// protects=A1 criterion 19 and the blind check itself: until a person has entered the bill the open email gives nothing of the agent's answer away, in no text, attribute or field, even where the server sent it by mistake, and offers neither Approve nor Reject; the form is empty, its lists are the whole company's, and an association's one account is not chosen for the person;
// fails_when=the page draws the proposal of a covered email, a field is filled or a choice is made for the person, a list is narrowed or begins with the agent's choice, Approve, Reject, "Record the bill by hand" or "Set aside" stands beside the form, or the coding's own heading is drawn;
// no_claim=the server's readings are stubbed: that the server leaves the answer out is its own tests'. The email's text holds what the sender wrote, the first amount among it.
test("nothing of the agent's answer is on the page before the check", async () => {
  // The worst case: a server that sends the whole proposal with the cover on.
  const leaking = {
    ...COVERED,
    coding: checked().coding,
  };
  open(leaking, FIRST);
  await main();
  expect(
    await screen.findByRole("heading", {
      name: "Check this one yourself first.",
    }),
  ).toBeTruthy();
  await screen.findByLabelText("Vendor");
  const text = everything();
  expect(text).not.toContain("Zzyzx");
  expect(text).not.toContain("Coding");
  expect(text).not.toContain("Mar 10, 2025 (");
  expect(text).not.toContain("125000");
  // The amount stands in the email's own text alone.
  const outside = text.replaceAll(BODY, "");
  expect(outside).not.toContain("1,250.00");
  expect(outside).not.toContain(PROPOSAL.id);
  expect(outside).not.toContain("6100 Landscaping");

  for (const name of [
    "Vendor",
    "Invoice number",
    "Invoice date",
    "Amount",
    "Association",
    "Account",
  ]) {
    expect(field(name).value, name).toBe("");
  }
  // The fields stand in the spec's order.
  expect(
    [...document.querySelectorAll(".inbox-check label")].map(
      (label) => label.firstChild?.textContent,
    ),
  ).toEqual([
    "Vendor",
    "Invoice number",
    "Invoice date",
    "Amount",
    "Association",
    "Account",
  ]);
  // Every active vendor and every association is offered, in the server's
  // order, and none is marked.
  expect(
    [...document.querySelectorAll("datalist option")].map((option) =>
      option.getAttribute("value"),
    ),
  ).toEqual([GREENWAY.name, RIVER.name]);
  await userEvent.selectOptions(field("Association"), BAKER.name);
  expect(field("Account").value).toBe("");
  expect(
    within(field("Account")).getByRole("group", { name: "Operating fund" }),
  ).toBeTruthy();

  for (const name of [
    "Approve",
    "Reject",
    "Record the bill by hand",
    "Set aside",
  ]) {
    expect(screen.queryByRole("button", { name }), name).toBeNull();
  }
  expect(button("Compare")).toBeTruthy();
  expect(button("This is not a bill to record")).toBeTruthy();
});

// protects=the blind check on the list and on the mark of a possible duplicate: a covered email's row keeps "To decide", carries "To check" and shows no association, vendor or amount, and the mark of an email it doubles does not say which bill that one led to until the check is done;
// fails_when=the row's second pill is missing or takes the place of the first, a value is drawn where the server sent none, or the mark of a covered email names the other's vendor, number, amount or association;
// no_claim=whether the server leaves the values out of a row is its own tests'; the second email may be opened by itself, as its own bill is no answer to this check.
test("the list and the mark of a duplicate give nothing away", async () => {
  const other = {
    id: id(2),
    received_date: "2025-03-09",
    subject: "The first one",
    status: "recorded_by_hand" as const,
  };
  const bill = {
    id: id(71),
    association: ABBOTT,
    vendor: GREENWAY,
    account: { code: "6100", name: "Landscaping" },
    fund: { code: "operating", name: "Operating fund" },
    invoice_number: "CHECK-0003",
    invoice_date: "2025-03-10",
    amount_cents: 99900,
    description: "Mowing",
  };
  // The server sends no bill while the email is covered. Both cases are
  // drawn: what it sends, and one that sent the bill by mistake.
  const twins = (given: typeof bill | null) => [
    { email: other, bill: given },
    {
      email: { ...other, id: id(3), status: "needs_person" as const },
      bill: null,
    },
  ];
  const doubled = { ...COVERED, duplicate_details: twins(bill) };
  const { state } = open(doubled, FIRST, {}, "/invoices");
  const link = await screen.findByRole("link", { name: "Corrected invoice" });
  const cells = [...(link.closest("tr")?.cells ?? [])].map(
    (cell) => cell.textContent,
  );
  expect(cells).toEqual([
    "Mar 10, 2025",
    "billing@example.com",
    "Corrected invoice",
    "",
    "",
    "",
    "To decide To check",
  ]);
  await userEvent.click(link);
  expect(await screen.findAllByText("Possible duplicate.")).toHaveLength(2);
  expect(everything()).not.toContain("It led to a bill");
  // Of each alike, whether or not it led to one.
  expect(
    screen.getAllByText(/If it led to a bill, that is shown after the check\./),
  ).toHaveLength(2);
  expect(everything()).not.toContain("999.00");
  // The list gave its place to the check.
  expect(screen.queryByRole("table")).toBeNull();

  // Once it is checked the mark says what it says of any other email.
  state.email = {
    ...checked({ check: check({ differs: [] }), check_state: "right" }),
    duplicate_details: doubled.duplicate_details,
  };
  await queryClient.invalidateQueries({ queryKey: ["invoice-email", EMAIL] });
  expect(await screen.findByText(/It led to a bill/)).toBeTruthy();
  expect(screen.queryByText(/shown after the check/)).toBeNull();
});

// protects=A1 criterion 19: a check is sent as the person entered it, and where the two are the same the page says so and only then shows the agent's answer, with Approve and Reject as before;
// fails_when=a field is left out of the call or sent otherwise than typed, a key is used twice, the agreement is not said, or the two buttons do not come back;
// no_claim=the comparison is the server's.
test("two that agree: the page says so, and the decision is offered as before", async () => {
  const { state, sent } = open(COVERED, FIRST, {
    check_invoice_coding: () => {
      state.email = checked({
        check_state: "right",
        check: check({
          differs: [],
          bill: { ...ENTERED, amount_cents: 125000 },
          ruling_key: null,
        }),
      });
      return done({ check_id: id(51), differs: [] });
    },
  });
  await enter("$1,250.00");
  await press("Compare");
  expect(await screen.findByText("You and the agent agree.")).toBeTruthy();
  expect(sent).toHaveLength(1);
  expect(sent[0]?.payload).toEqual({
    email_id: EMAIL,
    not_a_bill: false,
    bill: {
      association_id: ABBOTT.id,
      vendor_id: GREENWAY.id,
      invoice_number: "CHECK-0003",
      invoice_date: "2025-03-10",
      amount_cents: 125000,
      expense_account_id: id(31),
    },
  } satisfies CheckPayload);
  // The agent's answer, and the decision, as today.
  expect(screen.getByText("Zzyzx spring cleanup")).toBeTruthy();
  expect(button("Approve")).toBeTruthy();
  expect(button("Reject")).toBeTruthy();
  // The keyboard's place is at the check's heading.
  expect(document.activeElement?.textContent).toBe("Check");
});

// protects=A1 criteria 20 and 21 and the point of the piece: where the two differ the page puts the two answers side by side beside the email's own text, a ruling is confirmed before it is sent, goes out under the server's key, and a wrong one is followed by the rejection and by the form that records the bill, filled with what the person entered, never with the agent's amount;
// fails_when=the email's text is not on the page while the two are compared or confirmed, a press on a verdict sends anything, the question lacks a field that differs or one of its two values, the ruling's key is made by the page, the rejection has another reason or is left out, the form holds the agent's amount or a description, or its button says anything but "Record the bill";
// no_claim=what the ledger does with the bill is the server's; the recording itself is the test of the form's.
test("a wrong one: compared beside the email, confirmed, rejected, and recorded from the check", async () => {
  const { state, sent } = open(COVERED, FIRST, {
    check_invoice_coding: () => {
      state.email = checked();
      return done({ check_id: id(51), differs: ["amount"] });
    },
    settle_invoice_check: () => {
      state.email = checked(WRONG_ONCE);
      return done({ ruling_id: id(61) });
    },
    reject_proposal: () => {
      state.email = checked({ ...WRONG_ONCE, status: "rejected" }, "rejected");
      return done();
    },
    record_vendor_invoice: () => done({ bill_id: id(71) }),
    mark_email_recorded: () => done(),
  });
  await enter();
  await press("Compare");
  expect(
    await screen.findByRole("heading", { name: "You and the agent differ." }),
  ).toBeTruthy();

  // Side by side, with the email's own text in the card beside them.
  const table = screen.getByRole("table");
  expect(
    within(table)
      .getAllByRole("row")
      .map((line) =>
        [...(line as HTMLTableRowElement).cells].map(
          (cell) => cell.textContent,
        ),
      ),
  ).toEqual([
    ["Field", "What you entered", "What the agent wrote"],
    ["Vendor", GREENWAY.name, GREENWAY.name],
    ["Invoice number", "CHECK-0003", "CHECK-0003"],
    ["Invoice date", "Mar 10, 2025", "Mar 10, 2025"],
    ["AmountDiffers", "$1,050.00", "$1,250.00"],
    ["Association", ABBOTT.name, ABBOTT.name],
    [
      "Account",
      "6100 Landscaping (Operating fund)",
      "6100 Landscaping (Operating fund)",
    ],
  ]);
  const body = () => document.querySelector(".inbox .inbox-detail .email-body");
  expect(body()?.textContent).toBe(BODY);
  expect(table.closest(".inbox-check")?.parentElement?.className).toBe("inbox");
  for (const name of ["Approve", "Reject"]) {
    expect(screen.queryByRole("button", { name }), name).toBeNull();
  }

  // The first press sends nothing: it asks.
  await press("The agent's answer is wrong");
  expect(sent.map((call) => call.command)).toEqual(["check_invoice_coding"]);
  const card = document.querySelector(".inbox-check");
  expect(card?.textContent).toContain(
    "Amount: you entered $1,050.00. The agent wrote $1,250.00.",
  );
  expect(card?.textContent).toContain(
    "Read the email once more. You are saying that the agent's answer is wrong. You cannot change this afterwards; another person can.",
  );
  expect(card?.textContent).not.toContain("Vendor:");
  expect(body()?.textContent).toBe(BODY);
  // It can be left.
  await press("Go back");
  expect(sent).toHaveLength(1);
  await press("The agent's answer is wrong");
  await press("Confirm");

  // The form, filled with what the person entered a minute before.
  expect(
    await screen.findByRole("heading", { name: "Record the bill by hand" }),
  ).toBeTruthy();
  expect(sent.slice(1)).toEqual([
    {
      command: "settle_invoice_check",
      key: `invoice-check:${id(51)}:ruling:1`,
      payload: { check_id: id(51), verdict: "agent_wrong" },
    },
    {
      command: "reject_proposal",
      key: expect.any(String),
      payload: { proposal_id: PROPOSAL.id, reason: "The check found it wrong" },
    },
  ]);
  expect((await screen.findByLabelText("Amount")).getAttribute("value")).toBe(
    "1,050.00",
  );
  expect(field("Association").value).toBe(ABBOTT.id);
  expect(field("Vendor").value).toBe(GREENWAY.id);
  expect(field("Invoice number").value).toBe("CHECK-0003");
  expect(field("Invoice date").value).toBe("2025-03-10");
  expect(field("Fund").value).toBe("operating");
  expect(field("Account").value).toBe(id(31));
  expect(field("Description").value).toBe("");
  expect(document.activeElement).toBe(field("Description"));

  await userEvent.type(field("Description"), "Spring cleanup");
  await press("Record the bill");
  await waitFor(() =>
    expect(sent.map((call) => call.command)).toContain("mark_email_recorded"),
  );
  const recorded = sent.find(
    (call) => call.command === "record_vendor_invoice",
  );
  expect(recorded?.key).toBe(`invoice-inbox:bill:${EMAIL}`);
  expect(recorded?.payload).toMatchObject({
    amount_cents: 105000,
    description: "Spring cleanup",
  });
});

// protects=A1 criterion 21: a ruling whose rejection failed is counted once: the page says that it is counted as wrong and that the proposal still waits, offers Reject alone, and a press on it sends the rejection and no second ruling;
// fails_when=the ruling is sent again, Approve comes back, two Rejects stand on the page, or a later visit cannot finish;
// no_claim=the failure is a stubbed answer.
test("a ruling whose rejection failed is finished later, and never sent twice", async () => {
  let fail = true;
  const { state, sent } = open(checked(), FIRST, {
    settle_invoice_check: () => {
      state.email = checked(WRONG_ONCE);
      return done({ ruling_id: id(61) });
    },
    reject_proposal: () => {
      if (fail) {
        return json(500, {
          outcome: "failed",
          error_code: "internal_error",
          detail: "internal_error",
          audit_id: id(91),
        });
      }
      state.email = checked({ ...WRONG_ONCE, status: "rejected" }, "rejected");
      return done();
    },
  });
  await screen.findByRole("heading", { name: "You and the agent differ." });
  await press("The agent's answer is wrong");
  await press("Confirm");
  const line = await screen.findByText("Counted as wrong.");
  expect(line.parentElement?.textContent).toBe(
    "Counted as wrong. The proposal still waits.",
  );
  expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
  expect(screen.getAllByRole("button", { name: "Reject" })).toHaveLength(1);

  fail = false;
  await press("Reject");
  expect(
    await screen.findByRole("heading", { name: "Record the bill by hand" }),
  ).toBeTruthy();
  expect(
    sent.filter((call) => call.command === "settle_invoice_check"),
  ).toHaveLength(1);
  const rejections = sent.filter((call) => call.command === "reject_proposal");
  expect(rejections).toHaveLength(2);
  expect(rejections[1]).toEqual(rejections[0]);
});

// protects=A1 criterion 21, the other way: a first ruling that the agent's answer is right moves the record alone, and the proposal is then decided as any other; and a second ruling that it was wrong rejects nothing by itself, though the proposal still waits;
// fails_when=a rejection or a recording follows either ruling, Approve is not offered after the first, or it is offered after the second;
// no_claim=which state follows two rulings is the server's rule.
test("the agent's answer is right after all: nothing is rejected, by the first ruling or by the second", async () => {
  const right = {
    check_state: "right" as const,
    check: check({
      rulings: [ruling(1, "agent_right", FIRST)],
      ruling_key: `invoice-check:${id(51)}:ruling:2`,
    }),
  };
  const first = open(checked(), FIRST, {
    settle_invoice_check: () => {
      first.state.email = checked(right);
      return done({ ruling_id: id(61) });
    },
    reject_proposal: done(),
  });
  await screen.findByRole("heading", { name: "You and the agent differ." });
  await press("The agent's answer is right");
  expect(first.sent).toEqual([]);
  await press("Confirm");
  expect(await screen.findByText("Counted as right.")).toBeTruthy();
  expect(first.sent.map((call) => [call.command, call.payload])).toEqual([
    ["settle_invoice_check", { check_id: id(51), verdict: "agent_right" }],
  ]);
  for (const name of ["Approve", "Reject"]) {
    expect(screen.getAllByRole("button", { name }), name).toHaveLength(1);
  }
  cleanup();
  queryClient.clear();

  const second = open(checked(right), SECOND, {
    settle_invoice_check: () => {
      second.state.email = checked({
        check_state: "wrong",
        check: check({
          rulings: [
            ruling(1, "agent_right", FIRST, false),
            ruling(2, "agent_wrong", SECOND),
          ],
          ruling_key: null,
        }),
      });
      return done({ ruling_id: id(62) });
    },
    reject_proposal: done(),
  });
  await screen.findByText("Counted as right.");
  await press("I see it otherwise");
  await press("Confirm");
  expect(await screen.findByText("Counted as wrong.")).toBeTruthy();
  expect(second.sent.map((call) => [call.command, call.payload])).toEqual([
    ["settle_invoice_check", { check_id: id(51), verdict: "agent_wrong" }],
  ]);
  expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
  expect(screen.getAllByRole("button", { name: "Reject" })).toHaveLength(1);
});

// protects=an email that holds no bill is said to be none only after a question that says it is final, with nothing typed lost on Cancel; and once the agent's answer is ruled wrong and rejected a person can still record a bill, on an empty form, since the check cannot be made again;
// fails_when=the first press sends anything, Cancel empties a field, a bill is sent with the check, the question on the ruling does not say both sides, the page ends with no way to the bill, or the form opens by itself or holds a value;
// no_claim=the words of a bill that is none are the server's `not_a_bill`.
test("not a bill to record: asked first, ruled on, rejected, and the bill can still be recorded", async () => {
  const none = {
    not_a_bill: true,
    bill: null,
    differs: ["not_a_bill" as const],
  };
  const { state, sent } = open(COVERED, FIRST, {
    check_invoice_coding: () => {
      state.email = checked({ check: check(none) });
      return done({ check_id: id(51), differs: ["not_a_bill"] });
    },
    settle_invoice_check: () => {
      state.email = checked({
        check_state: "wrong",
        check: check({ ...none, rulings: [ruling(1, "agent_wrong", FIRST)] }),
      });
      return done({ ruling_id: id(61) });
    },
    reject_proposal: () => {
      state.email = checked(
        {
          status: "rejected",
          check_state: "wrong",
          check: check({ ...none, rulings: [ruling(1, "agent_wrong", FIRST)] }),
        },
        "rejected",
      );
      return done();
    },
  });
  await enter();
  await press("This is not a bill to record");
  const asked = screen.getByText(/this is not a bill to record/).parentElement;
  expect(asked?.textContent).toBe(
    "Read the email once more. You are saying that this is not a bill to record. This is final: the check cannot be made again. Nothing you typed is sent.",
  );
  expect(document.activeElement).toBe(asked);
  expect(screen.queryByRole("button", { name: "Compare" })).toBeNull();
  await press("Cancel");
  expect(sent).toEqual([]);
  expect(document.activeElement).toBe(button("This is not a bill to record"));
  expect(
    [
      "Vendor",
      "Invoice number",
      "Invoice date",
      "Amount",
      "Association",
      "Account",
    ].map((name) => field(name).value),
  ).toEqual([
    GREENWAY.name,
    "CHECK-0003",
    "2025-03-10",
    "1,050.00",
    ABBOTT.id,
    id(31),
  ]);
  await press("This is not a bill to record");
  await press("Confirm");
  await screen.findByRole("heading", { name: "You and the agent differ." });
  expect(sent[0]?.payload).toEqual({
    email_id: EMAIL,
    not_a_bill: true,
    bill: null,
  });
  await press("The agent's answer is wrong");
  expect(document.querySelector(".inbox-check")?.textContent).toContain(
    "You said that this is not a bill to record. The agent wrote a bill of $1,250.00.",
  );
  await press("Confirm");
  expect(await screen.findByText("Counted as wrong.")).toBeTruthy();
  expect(screen.queryByLabelText("Description")).toBeNull();
  await press("Record the bill by hand");
  await screen.findByLabelText("Description");
  for (const name of ["Vendor", "Invoice number", "Invoice date", "Amount"]) {
    expect(field(name).value, name).toBe("");
  }
});

// protects=a question left open while another person rules: it is closed, the page says that someone ruled, and shows the ruling, so that a press on Confirm never becomes the second ruling, which nobody can change;
// fails_when=Confirm still stands once the email is read again with another key, a ruling is sent, or nothing says why the question went;
// no_claim=the server refuses a first ruling's key for another verdict by itself.
test("a question left open is closed when another person has ruled", async () => {
  const { state, sent } = open(checked(), FIRST);
  await screen.findByRole("heading", { name: "You and the agent differ." });
  await press("The agent's answer is wrong");
  expect(button("Confirm")).toBeTruthy();
  state.email = checked({
    check_state: "right",
    check: check({
      rulings: [ruling(1, "agent_right", SECOND)],
      ruling_key: `invoice-check:${id(51)}:ruling:2`,
    }),
  });
  await queryClient.invalidateQueries({ queryKey: ["invoice-email", EMAIL] });
  expect(await screen.findByText("Counted as right.")).toBeTruthy();
  expect(screen.getByRole("alert").textContent).toBe(
    "Someone ruled on this meanwhile.",
  );
  expect(screen.queryByRole("button", { name: "Confirm" })).toBeNull();
  expect(
    screen.getByText(new RegExp(`^${SECOND.label} ruled that`)),
  ).toBeTruthy();
  expect(sent).toEqual([]);
});

// protects=a command that was carried out and an email that could then not be read: the page says that it is saved, sends nothing more, and after "Fetch the email again" goes on where it was, to the two answers, to the form that records the bill or to the report;
// fails_when=nothing is said, the same thing can be sent again, a verdict can be pressed after the rejection, what is fetched shows the message still, or the form that records the bill does not open;
// no_claim=nothing.
test("saved, and the email could not be read: said, nothing more sent, and then gone on with", async () => {
  const words = "Saved. The email could not be fetched again.";
  const alert = async () =>
    (await screen.findByRole("alert")).firstChild?.textContent;

  // The check.
  const first = open(COVERED, FIRST, {
    check_invoice_coding: () => {
      first.state.email = checked();
      first.state.down = true;
      return done({ check_id: id(51), differs: ["amount"] });
    },
  });
  await enter();
  await press("Compare");
  expect(await alert()).toBe(words);
  expect(button("Compare").hasAttribute("disabled")).toBe(true);
  expect(button("This is not a bill to record").hasAttribute("disabled")).toBe(
    true,
  );
  // A second failure says the same again.
  await press("Fetch the email again");
  expect(await alert()).toBe(words);
  first.state.down = false;
  await press("Fetch the email again");
  expect(
    await screen.findByRole("heading", { name: "You and the agent differ." }),
  ).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(first.sent).toHaveLength(1);
  cleanup();
  queryClient.clear();

  // The ruling and the rejection after it.
  const second = open(checked(), FIRST, {
    settle_invoice_check: () => {
      second.state.email = checked(WRONG_ONCE);
      return done({ ruling_id: id(61) });
    },
    reject_proposal: () => {
      second.state.email = checked(
        { ...WRONG_ONCE, status: "rejected" },
        "rejected",
      );
      second.state.down = true;
      return done();
    },
  });
  await screen.findByRole("heading", { name: "You and the agent differ." });
  await press("The agent's answer is wrong");
  await press("Confirm");
  expect(await alert()).toBe(words);
  for (const name of [
    "The agent's answer is right",
    "The agent's answer is wrong",
  ]) {
    expect(button(name).hasAttribute("disabled"), name).toBe(true);
  }
  second.state.down = false;
  await press("Fetch the email again");
  expect(
    await screen.findByRole("heading", { name: "Record the bill by hand" }),
  ).toBeTruthy();
  expect((await screen.findByLabelText("Amount")).getAttribute("value")).toBe(
    "1,050.00",
  );
  expect(screen.queryByRole("alert")).toBeNull();
  expect(second.sent.map((call) => call.command)).toEqual([
    "settle_invoice_check",
    "reject_proposal",
  ]);
  cleanup();
  queryClient.clear();

  // The report of a mistake.
  const approved = checked(
    {
      status: "approved",
      check_state: null,
      check: null,
      can_report_mistake: true,
    },
    "approved",
  );
  const third = open(approved, FIRST, {
    report_invoice_mistake: () => {
      third.state.down = true;
      return done({ mistake_id: id(81) });
    },
  });
  await screen.findByText("Zzyzx spring cleanup");
  await press("Report a mistake in this bill");
  await userEvent.click(screen.getByLabelText("Amount"));
  await press("Report");
  await press("Confirm");
  expect(await alert()).toBe(words);
  expect(button("Confirm").hasAttribute("disabled")).toBe(true);
});

// protects=a command with no answer whose email cannot be read either: the page says that the result is not known, and sends nothing until the email is read;
// fails_when=the form can be sent again before that, the way to fetch it is missing, or what was typed is lost where nothing was saved;
// no_claim=nothing.
test("no answer, and the email could not be read: nothing more is sent until it is", async () => {
  const { state, sent } = open(COVERED, FIRST, {
    check_invoice_coding: () => {
      state.down = true;
      throw new TypeError("Failed to fetch");
    },
  });
  await enter();
  await press("Compare");
  expect((await screen.findByRole("alert")).firstChild?.textContent).toBe(
    "The result is not known. The email could not be fetched again.",
  );
  expect(button("Compare").hasAttribute("disabled")).toBe(true);
  fireEvent.submit(button("Compare").closest("form") as HTMLFormElement);
  state.down = false;
  await press("Fetch the email again");
  await waitFor(() =>
    expect(screen.getByRole("alert").textContent).toBe(
      "The result is not known. The email has been fetched again.",
    ),
  );
  expect(button("Compare").hasAttribute("disabled")).toBe(false);
  expect(field("Amount").value).toBe("1,050.00");
  expect(sent).toHaveLength(1);
});

// protects=one press, one command: while a check or a ruling is on its way its buttons are disabled, and a second one sent past them sends nothing; and once it is carried out the counts of what waits are asked again;
// fails_when=a second command goes out, a button can be pressed meanwhile, or the count beside the inbox stays as it was;
// no_claim=nothing.
test("a double press sends one check and one ruling, and the counts are asked again", async () => {
  const waiting = held(() => {
    state.email = checked();
    return done({ check_id: id(51), differs: ["amount"] });
  });
  const ruled = held(() => {
    state.email = checked({
      check_state: "right",
      check: check({
        rulings: [ruling(1, "agent_right", FIRST)],
        ruling_key: `invoice-check:${id(51)}:ruling:2`,
      }),
    });
    return done({ ruling_id: id(61) });
  });
  const { state, sent, fetched } = open(COVERED, FIRST, {
    check_invoice_coding: waiting.reply,
    settle_invoice_check: ruled.reply,
  });
  const counted = () =>
    fetched.seenAll().filter((call) => call.includes("/api/work/waiting"))
      .length;
  await enter();
  const before = counted();
  const form = button("Compare").closest("form") as HTMLFormElement;
  // Sent to the form itself, which no disabled button stops.
  fireEvent.submit(form);
  expect(button("Compare").hasAttribute("disabled")).toBe(true);
  expect(button("This is not a bill to record").hasAttribute("disabled")).toBe(
    true,
  );
  fireEvent.submit(form);
  waiting.go();
  await screen.findByRole("heading", { name: "You and the agent differ." });
  expect(sent.map((call) => call.command)).toEqual(["check_invoice_coding"]);
  await waitFor(() => expect(counted()).toBeGreaterThan(before));

  const then = counted();
  await press("The agent's answer is right");
  const confirm = button("Confirm");
  fireEvent.click(confirm);
  expect(confirm.hasAttribute("disabled")).toBe(true);
  fireEvent.click(confirm);
  ruled.go();
  await screen.findByText("Counted as right.");
  expect(sent.map((call) => call.command)).toEqual([
    "check_invoice_coding",
    "settle_invoice_check",
  ]);
  await waitFor(() => expect(counted()).toBeGreaterThan(then));
});

// protects=an account belongs to one association: once another is chosen the account is empty, and is chosen again before anything is sent;
// fails_when=the account of the association before is kept, shown or sent, or the page does not say what is missing;
// no_claim=the server refuses another association's account by itself.
test("another association empties the account", async () => {
  const { sent } = open(COVERED, FIRST, { check_invoice_coding: done() });
  await enter();
  expect(field("Account").value).toBe(id(31));
  await userEvent.selectOptions(field("Association"), BAKER.name);
  expect(field("Account").value).toBe("");
  // Sent to the form itself, past the browser's own stop at an empty field.
  fireEvent.submit(button("Compare").closest("form") as HTMLFormElement);
  expect(screen.getByRole("alert").textContent).toBe("Choose the account.");
  // Back again, it is still to be chosen.
  await userEvent.selectOptions(field("Association"), ABBOTT.name);
  expect(field("Account").value).toBe("");
  expect(sent).toEqual([]);
  await userEvent.selectOptions(field("Association"), BAKER.name);
  await userEvent.selectOptions(field("Account"), "6100 Landscaping");
  await press("Compare");
  await waitFor(() => expect(sent).toHaveLength(1));
  expect(sent[0]?.payload.bill).toMatchObject({
    association_id: BAKER.id,
    expense_account_id: id(34),
  });
});

// protects=what belongs to one email stays with it: a question asked on one is not on the next, and a ruling that ends after the person has gone to another email is followed by no rejection and says nothing there;
// fails_when=the question stands on the second email, its buttons are held by the first's command, a rejection is sent after the person left, or a message or a form of the first is drawn on it;
// no_claim=that the first then says "The proposal still waits." is the test of a rejection that failed.
test("another email is opened during a question and during a ruling", async () => {
  const second = id(2);
  const twin = {
    email: {
      id: second,
      received_date: "2025-03-09",
      subject: "The first one",
      status: "proposed" as const,
    },
    bill: null,
  };
  const other = checked({ id: second, subject: "The first one" });
  const doubled = checked({ duplicate_details: [twin] });
  const ruled = held(() => done({ ruling_id: id(61) }));
  const go = async () => {
    await userEvent.click(screen.getByRole("link", { name: "The first one" }));
    expect(
      await screen.findByRole("heading", { name: "The first one" }),
    ).toBeTruthy();
  };

  open(doubled, FIRST, {}, undefined, other);
  await screen.findByRole("heading", { name: "You and the agent differ." });
  await press("The agent's answer is wrong");
  await go();
  expect(screen.queryByRole("button", { name: "Confirm" })).toBeNull();
  expect(button("The agent's answer is wrong")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  cleanup();
  queryClient.clear();

  const { sent } = open(
    doubled,
    FIRST,
    { settle_invoice_check: ruled.reply, reject_proposal: done() },
    undefined,
    other,
  );
  await screen.findByRole("heading", { name: "You and the agent differ." });
  await press("The agent's answer is wrong");
  await press("Confirm");
  await go();
  expect(button("The agent's answer is wrong").hasAttribute("disabled")).toBe(
    false,
  );
  await waitFor(() => expect(sent).toHaveLength(1));
  await act(async () => {
    ruled.go();
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  expect(sent.map((call) => call.command)).toEqual(["settle_invoice_check"]);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(
    screen.queryByRole("heading", { name: "Record the bill by hand" }),
  ).toBeNull();
  expect(button("The agent's answer is wrong")).toBeTruthy();
});

// protects=A1 criterion 22: a settled check shows both values, who ruled and when to whoever may decide; the one who ruled cannot rule again, another person can once, against the first, after the same question, and that ruling moves no proposal and no bill; both then stand with "This one counts" at the second, and where the books differ the page says not to pay;
// fails_when="I see it otherwise" is offered to the person who ruled or after two rulings, the second ruling repeats the first's verdict or is sent unconfirmed, a rejection or a recording follows it, "This one counts" stands at the first, or the warning is missing;
// no_claim=the server refuses the same person and the same verdict by itself.
test("another person turns a ruling round, once, and the books are said to differ", async () => {
  const recorded = {
    status: "recorded_by_hand" as const,
    ...WRONG_ONCE,
  };
  const mine = open(checked(recorded, "rejected"), FIRST);
  expect(await screen.findByText("Counted as wrong.")).toBeTruthy();
  expect(
    screen.getByText("Only another person can rule on this again."),
  ).toBeTruthy();
  expect(
    screen.queryByRole("button", { name: "I see it otherwise" }),
  ).toBeNull();
  expect(mine.sent).toEqual([]);
  cleanup();
  queryClient.clear();

  const { state, sent } = open(checked(recorded, "rejected"), SECOND, {
    settle_invoice_check: () => {
      state.email = checked(
        {
          status: "recorded_by_hand",
          check_state: "right",
          check: check({
            rulings: [
              ruling(1, "agent_wrong", FIRST, false),
              ruling(2, "agent_right", SECOND),
            ],
            ruling_key: null,
          }),
          books_differ: { bill_id: id(71), differs: ["amount"] },
        },
        "rejected",
      );
      return done({ ruling_id: id(62) });
    },
  });
  await screen.findByText("Counted as wrong.");
  await press("I see it otherwise");
  const card = document.querySelector(".inbox-check");
  expect(card?.textContent).toContain(
    `Amount: ${FIRST.label} entered $1,050.00. The agent wrote $1,250.00.`,
  );
  expect(card?.textContent).toContain(
    "You are saying that the agent's answer is right.",
  );
  expect(card?.textContent).toContain("the last: nobody can change it");
  expect(sent).toEqual([]);
  await press("Confirm");
  expect(await screen.findByText("Counted as right.")).toBeTruthy();
  expect(sent).toEqual([
    {
      command: "settle_invoice_check",
      key: `invoice-check:${id(51)}:ruling:2`,
      payload: { check_id: id(51), verdict: "agent_right" },
    },
  ]);
  const counted = screen.getAllByText("This one counts.");
  expect(counted).toHaveLength(1);
  expect(counted[0]?.parentElement?.textContent).toContain(
    `${SECOND.label} ruled that the agent's answer is right`,
  );
  expect(
    screen.getByText(/The bill in the books is not the answer that now counts/)
      .textContent,
  ).toBe(
    "The bill in the books is not the answer that now counts. Do not approve it for payment. What differs: Amount.",
  );
  expect(
    screen.queryByRole("button", { name: "I see it otherwise" }),
  ).toBeNull();
});

// protects=each refusal of the check and of the ruling reads as its own sentence, and the email is read again after it;
// fails_when=a code is printed, falls to "Not saved." where it has words, or the page keeps offering what the server no longer takes;
// no_claim=when the server refuses is its own tests'.
test("a refusal says what is the matter, and the email is read again", async () => {
  for (const [code, words] of [
    ["not_drawn", "This one does not need a check."],
    ["already_checked", "Someone has checked this one already."],
    ["proposal_not_pending", "This was decided meanwhile."],
    [
      "account_not_of_association",
      "This account is not one of that association's expense accounts.",
    ],
  ] as const) {
    const { fetched } = open(COVERED, FIRST, {
      check_invoice_coding: refused(409, code),
    });
    await enter();
    const reads = () =>
      fetched.seen().filter((call) => call.endsWith(EMAIL)).length;
    const before = reads();
    await press("Compare");
    expect((await screen.findByRole("alert")).textContent).toBe(words);
    expect(reads()).toBe(before + 1);
    // What was typed is still there.
    expect(field("Amount").value).toBe("1,050.00");
    cleanup();
    queryClient.clear();
  }
  for (const [code, words] of [
    ["same_person", "Only another person can rule on this again."],
    ["same_verdict", "That is what the first ruling says."],
    ["already_settled", "This was ruled on twice already."],
    [
      "nothing_to_settle",
      "You and the agent agree. There is nothing to rule on.",
    ],
    ["key_reuse_mismatch", "Someone ruled on this meanwhile."],
  ] as const) {
    const { sent } = open(checked(), FIRST, {
      settle_invoice_check: refused(409, code),
    });
    await screen.findByRole("heading", { name: "You and the agent differ." });
    await press("The agent's answer is wrong");
    await press("Confirm");
    expect((await screen.findByRole("alert")).textContent).toBe(words);
    // A refused ruling is followed by no rejection.
    expect(sent.map((call) => call.command)).toEqual(["settle_invoice_check"]);
    cleanup();
    queryClient.clear();
  }
});

// protects=a command the server could not read, or that names something that is gone, is said in the words of that command, and of the field where the server names one;
// fails_when=a ruling or a report is told that the bill's number, day or amount is wrong, a report or a ruling is told that a vendor was not found, a field the server names is not named, or the server's own text is printed;
// no_claim=the place in the server's text is stubbed, in the form `payload_error_detail` of `server/actions/registry.py` gives it.
test("an unread command is said in its own words", async () => {
  const approved = checked(
    {
      status: "approved",
      check_state: null,
      check: null,
      can_report_mistake: true,
    },
    "approved",
  );
  const compare = async () => {
    await enter();
    await press("Compare");
  };
  const rule = async () => {
    await screen.findByRole("heading", { name: "You and the agent differ." });
    await press("The agent's answer is right");
    await press("Confirm");
  };
  const report = async () => {
    await screen.findByText("Zzyzx spring cleanup");
    await press("Report a mistake in this bill");
    await userEvent.click(screen.getByLabelText("Amount"));
    await press("Report");
    await press("Confirm");
  };
  const check422 = (place: string) =>
    [
      COVERED,
      "check_invoice_coding",
      compare,
      refused(422, "validation_error", place),
    ] as const;
  for (const [email, command, send, answer, words] of [
    [
      ...check422("payload.bill.invoice_number: string_too_long"),
      "The invoice number could not be read. It has 1 to 100 characters.",
    ],
    [
      ...check422("payload.bill.amount_cents: greater_than_equal"),
      "The amount could not be read. It is more than 0, in dollars and cents.",
    ],
    [
      ...check422("payload: value_error"),
      "The check could not be read. Nothing was saved.",
    ],
    [
      COVERED,
      "check_invoice_coding",
      compare,
      refused(404, "not_found"),
      "The email, the vendor, the association or the account was not found. Nothing was saved.",
    ],
    [
      checked(),
      "settle_invoice_check",
      rule,
      refused(422, "validation_error", "payload.check_id: uuid_parsing"),
      "The ruling could not be read. Nothing was saved.",
    ],
    [
      checked(),
      "settle_invoice_check",
      rule,
      refused(404, "not_found"),
      "The check was not found. Nothing was saved.",
    ],
    [
      approved,
      "report_invoice_mistake",
      report,
      refused(422, "validation_error", "payload.note: string_too_long"),
      "What is wrong could not be read. It has at most 500 characters.",
    ],
    [
      approved,
      "report_invoice_mistake",
      report,
      refused(404, "not_found"),
      "The email was not found. Nothing was saved.",
    ],
  ] as const) {
    open(email, FIRST, { [command]: answer });
    await send();
    expect((await screen.findByRole("alert")).textContent, words).toBe(words);
    expect(everything()).not.toContain("string_too_long");
    cleanup();
    queryClient.clear();
  }
});

// protects=a check is not sent with a vendor the company does not have or an amount that cannot be read, and the page says which;
// fails_when=either is sent, the wrong field is named, or the message stays once the name is right;
// no_claim=nothing.
test("a name that is no vendor and an amount that is none send nothing", async () => {
  const { sent } = open(COVERED, FIRST);
  await enter("12.5");
  await userEvent.clear(field("Vendor"));
  await userEvent.type(field("Vendor"), "Greenway");
  await press("Compare");
  expect(screen.getByRole("alert").textContent).toBe(
    "No active vendor has this name. Choose one from the list.",
  );
  expect(document.activeElement).toBe(field("Vendor"));
  await userEvent.clear(field("Vendor"));
  await userEvent.type(field("Vendor"), "greenway lawn care");
  expect(screen.queryByRole("alert")).toBeNull();
  await press("Compare");
  expect(screen.getByRole("alert").textContent).toContain("amount");
  // A number of spaces alone is none, and the page names the field.
  await userEvent.clear(field("Invoice number"));
  await userEvent.type(field("Invoice number"), "   ");
  await press("Compare");
  expect(screen.getByRole("alert").textContent).toBe(
    "Enter the invoice number.",
  );
  expect(document.activeElement).toBe(field("Invoice number"));
  expect(sent).toEqual([]);
});

// protects=a vendor's name in other letters' case is taken only where one vendor alone has it: of two that are alike neither is taken for the person;
// fails_when=the first of two alike is sent, or the exact name of one of them is refused;
// no_claim=that no two vendors of a company have one name is the database's.
test("of two vendors alike but for their letters neither is taken", async () => {
  const alike = { id: id(23), name: "GREENWAY LAWN CARE", standing: null };
  const { state, sent } = open(COVERED, FIRST, {
    check_invoice_coding: done(),
  });
  state.options = { ...OPTIONS, vendors: [...OPTIONS.vendors, alike] };
  await enter();
  await userEvent.clear(field("Vendor"));
  await userEvent.type(field("Vendor"), "greenway lawn care");
  await press("Compare");
  expect(screen.getByRole("alert").textContent).toBe(
    "No active vendor has this name. Choose one from the list.",
  );
  expect(sent).toEqual([]);
  await userEvent.clear(field("Vendor"));
  await userEvent.type(field("Vendor"), alike.name);
  await press("Compare");
  await waitFor(() => expect(sent).toHaveLength(1));
  expect(sent[0]?.payload.bill).toMatchObject({ vendor_id: alike.id });
});

// protects=what the agent wrote stands with no tick once a person found it wrong, by a ruling or by a report, and with its ticks where nobody did; and beside a check the email's own card has a name and can be reached with the keyboard, since it scrolls by itself on a small window;
// fails_when=an answer that was ruled wrong or reported stands in the list with the ticks, one that was ruled right loses them, or the card has no name or no stop beside a check, or keeps either without one;
// no_claim=how the tick is drawn, and what is in view on a small window, are `web/src/invoiceCheckFiles.test.ts`'s and the browser file's.
test("an answer found wrong has no ticks, and the email beside a check can be reached", async () => {
  const mistake = {
    id: id(81),
    fields: ["amount" as const],
    note: null,
    by_id: FIRST.id,
    by: FIRST.label,
    at: AT,
  };
  const right = {
    check_state: "right" as const,
    check: check({ rulings: [ruling(1, "agent_right", FIRST)] }),
  };
  for (const [email, classes] of [
    [checked({ ...WRONG_ONCE, status: "rejected" }, "rejected"), "wrong"],
    [checked({ ...right, status: "approved", mistake }, "approved"), "wrong"],
    [checked(right), "right"],
  ] as const) {
    open(email, FIRST);
    await screen.findByText("Zzyzx spring cleanup");
    expect(document.querySelector("dl.coding")?.className).toBe(
      classes === "wrong" ? "coding check-wrong" : "coding",
    );
    expect(screen.queryByRole("region", { name: "The email" })).toBeNull();
    cleanup();
    queryClient.clear();
  }
  open(checked(), FIRST);
  const card = await screen.findByRole("region", { name: "The email" });
  expect(card.tabIndex).toBe(0);
  expect(card.className).toBe("inbox-detail");
  expect(card.textContent).toContain(BODY);
});

const LONGER =
  "The email is longer than this box. Scroll inside it to read the rest.";

/** Gives every element these two heights: jsdom lays nothing out. */
function heights(whole: number, seen: number) {
  vi.spyOn(Element.prototype, "scrollHeight", "get").mockReturnValue(whole);
  vi.spyOn(Element.prototype, "clientHeight", "get").mockReturnValue(seen);
}

// protects=a person who compares or confirms on a small window is told when the email goes on below the edge of its card, so that a line at its end, such as a correction, is not missed;
// fails_when=the line is not directly under the card at either step, or the card has then no name or cannot be reached with the keyboard;
// no_claim=the two heights are stubbed: that the card is cut at less than half of a small window is the style sheet's, and how the line looks is judged from a drawing.
test("an email longer than its card says so, at both steps", async () => {
  heights(500, 380);
  open(checked(), FIRST);
  const card = await screen.findByRole("region", { name: "The email" });
  expect(card.tabIndex).toBe(0);
  expect(card.nextElementSibling?.textContent).toBe(LONGER);
  await press("The agent's answer is wrong");
  expect(screen.getByRole("button", { name: "Confirm" })).toBeTruthy();
  expect(card.tabIndex).toBe(0);
  expect(card.nextElementSibling?.textContent).toBe(LONGER);
});

// protects=the line that an email goes on below its card stands only where it does;
// fails_when=the line is drawn at either step for an email that fits its card;
// no_claim=the two heights are stubbed.
test("an email that fits its card says nothing of its length", async () => {
  heights(380, 380);
  open(checked(), FIRST);
  await screen.findByRole("region", { name: "The email" });
  expect(screen.queryByText(LONGER)).toBeNull();
  await press("The agent's answer is wrong");
  expect(screen.getByRole("button", { name: "Confirm" })).toBeTruthy();
  expect(screen.queryByText(LONGER)).toBeNull();
});

// protects=a person who may only read sees that a check waits, and later what it came to, with nothing to press;
// fails_when=the form or a button is drawn for a read-only person, the agent's answer is drawn before the check, or the page is silent about why it is not there;
// no_claim=the server refuses such a person by itself.
test("a read-only person sees the marks and no form", async () => {
  const reader = person(3, { role: "read_only" });
  open({ ...COVERED, coding: checked().coding }, reader);
  expect(await screen.findByText(/It was picked for a check/)).toBeTruthy();
  expect(everything()).not.toContain("Zzyzx");
  expect(screen.queryByLabelText("Vendor")).toBeNull();
  cleanup();
  queryClient.clear();

  open(checked(), reader);
  expect(
    await screen.findByText(`${FIRST.label} and the agent differ.`),
  ).toBeTruthy();
  for (const name of [
    "The agent's answer is right",
    "The agent's answer is wrong",
    "Approve",
    "Reject",
  ]) {
    expect(screen.queryByRole("button", { name }), name).toBeNull();
  }
});

// protects=A1 criterion 26 and the report of a mistake found later: it is asked for before it is sent, holds the fields and the words, says what it does not do, and once reported the email says who found what and offers no second;
// fails_when=an empty report is sent, a press on Report sends before the question, a field is sent out of the server's order, the four sentences are not on the page before it is sent, or the button stays;
// no_claim=nothing takes a report back, and the page says so.
test("a mistake found later is reported once, after a question", async () => {
  const approved = checked(
    {
      status: "approved",
      check_state: null,
      check: null,
      can_report_mistake: true,
    },
    "approved",
  );
  const { state, sent } = open(approved, FIRST, {
    report_invoice_mistake: () => {
      state.email = {
        ...approved,
        can_report_mistake: false,
        mistake: {
          id: id(81),
          fields: ["vendor", "amount"],
          note: "The total is wrong",
          by_id: FIRST.id,
          by: FIRST.label,
          at: AT,
        },
      };
      return done({ mistake_id: id(81) });
    },
  });
  await screen.findByText("Zzyzx spring cleanup");
  await press("Report a mistake in this bill");
  await press("Report");
  expect(screen.getByRole("alert").textContent).toBe(
    "Choose what is wrong, or write it.",
  );
  expect(
    screen
      .getAllByRole("checkbox")
      .map((box) => box.parentElement?.textContent),
  ).toEqual([
    "Association",
    "Vendor",
    "Invoice number",
    "Invoice date",
    "Amount",
    "Account",
    "Not a bill",
  ]);
  await userEvent.click(screen.getByLabelText("Amount"));
  await userEvent.click(screen.getByLabelText("Vendor"));
  await userEvent.type(
    screen.getByLabelText("What is wrong"),
    "The total is wrong",
  );
  await press("Report");
  expect(sent).toEqual([]);
  expect(
    screen.getByText(
      "This is counted in the agent's record. It does not change the bill, and nothing here can take it back. Do not approve it for payment. The right bill cannot be recorded under the same invoice number.",
    ),
  ).toBeTruthy();
  await press("Confirm");
  expect(
    await screen.findByText("What is wrong: Vendor, Amount."),
  ).toBeTruthy();
  expect(sent[0]?.payload).toEqual({
    email_id: EMAIL,
    fields: ["vendor", "amount"],
    note: "The total is wrong",
  });
  expect(
    screen.queryByRole("button", { name: "Report a mistake in this bill" }),
  ).toBeNull();
});

// protects=a rejected email that no check found wrong offers the recording of its bill with an empty form, so that inbox rule 6 has the one exception and no other;
// fails_when=the form of such an email holds a value of the agent's or of a check that was ruled right, or "Set aside" is offered for a decided email;
// no_claim=nothing.
test("another rejected email offers an empty form", async () => {
  open(
    checked(
      {
        status: "rejected",
        check_state: "right",
        check: check({ rulings: [ruling(1, "agent_right", FIRST)] }),
      },
      "rejected",
    ),
    FIRST,
  );
  await screen.findByText("Counted as right.");
  expect(screen.queryByRole("button", { name: "Set aside" })).toBeNull();
  await press("Record the bill by hand");
  for (const name of [
    "Amount",
    "Vendor",
    "Association",
    "Invoice number",
    "Description",
  ]) {
    expect(
      ((await screen.findByLabelText(name)) as HTMLInputElement).value,
      name,
    ).toBe("");
  }
  expect(button("Record bill")).toBeTruthy();
});

// The form that records the bill of an invoice a vendor sent
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md, "The form that records the
// bill"), with stubbed answers: what it opens with, what a change of the
// association sets again, the one command it sends, and every way that
// command can end.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { json } from "../../test/helpers";
import type { Detail } from "./reading";
import {
  ABBOTT,
  account,
  BILL_KEY,
  BIRCH,
  bill,
  card,
  detail,
  detailOf,
  executed,
  holdWaiting,
  noAnswer,
  OPTIONS,
  open,
  pane,
  paneButtons,
  RECORD_PATH,
  refusal,
  row,
  saidWaitingChanged,
  sentTo,
  server,
  staff,
  stub,
  VENDOR_ID,
  waitingIsStale,
} from "./support";

// A fixed day stands in the place of today: the reader's day.
vi.mock("../../times", async (original) => ({
  ...(await original<typeof import("../../times")>()),
  readersDay: () => "2026-12-15",
}));

const WAITS = row(1);
const RECORDED = row(1, "recorded");
const CEDAR_ID = "01960000-0000-7000-8000-0000000000a3";
const FIELDS = [
  "Association",
  "Invoice number",
  "Invoice date",
  "Amount",
  "Fund",
  "Account",
  "Description",
];

const field = (name: string) =>
  within(card()).getByLabelText(name) as HTMLInputElement;
/** What the form shows, field by field, in its order. */
const shown = () => FIELDS.map((name) => field(name).value);
const button = (name: string) =>
  within(card()).getByRole("button", { name }) as HTMLButtonElement;
const said = () => within(card()).queryByRole("alert")?.textContent ?? null;

async function openForm(of: Detail) {
  const view = await open(staff("manager"), of);
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Record the bill" }),
  );
  await screen.findByLabelText("Association");
  return view;
}

// protects=criterion 9: the form opens beside the invoice, in the list's place, with what the vendor typed and the account of the vendor's trade with its fund, the vendor as text with its standing and no field, no due day, and the line that says where the fields came from; the choices are asked on the reader's day;
// fails_when=a field opens empty or with another value, the first fund or account stands where the trade's is another, the vendor or a due day is a field, the fields stand in another order, the line is missing, or the pane still offers its buttons;
// no_claim=the answers are stubbed; which code is the trade's is the server's test.
test("the form opens with what the vendor typed and the account of its trade", async () => {
  const of = detail(
    row(1, "waiting", {
      vendor: {
        id: VENDOR_ID,
        name: "Greenway Lawn Care",
        standing: { state: "license_expired", soon_days: 30 },
      },
    }),
  );
  const { seen } = server(of, noAnswer);
  await openForm(of);
  expect(seen()).toContain(`${OPTIONS}?on=2026-12-15`);
  expect(shown()).toEqual([
    ABBOTT.id,
    "GW-1001",
    "2026-12-01",
    "1,250.00",
    "operating",
    account(3),
    "Mowing of the common areas",
  ]);
  expect(
    Array.from(card().querySelectorAll("label"), (label) =>
      (label.firstChild?.textContent ?? "").trim(),
    ),
  ).toEqual(FIELDS);
  expect(
    within(card()).getByText(
      "These fields came from the vendor. Check them before you record the bill.",
    ),
  ).toBeTruthy();
  expect(card().querySelector("dd")?.textContent).toBe("Greenway Lawn Care");
  expect(card().querySelector(".vendor-mark")?.textContent).toBe(
    "License expired",
  );
  expect(card().textContent).not.toContain("The vendor typed");
  expect(document.activeElement).toBe(field("Association"));
  expect(document.querySelector(".inbox-list")).toBeNull();
  expect(paneButtons()).toEqual([]);
});

// protects=criterion 9: where the vendor typed a name no association is chosen, the typed name stands beside the field as text, and fund and account are empty; choosing an association, and choosing another, sets both again by the same rule whatever was chosen before, and both are empty where it has no account of the trade;
// fails_when=an association is chosen by its typed name, the name is missing or set as HTML, a person's own choice of an account outlives a change of the association, an account of the first association stays, or a fund is set with no account;
// no_claim=the answers are stubbed.
test("a change of the association sets the fund and the account again", async () => {
  const of = detail(
    row(1, "waiting", {
      association: { id: null, name: "<b>Abbott Townhomes</b>" },
    }),
  );
  server(of, noAnswer);
  await openForm(of);
  expect(shown().slice(0, 1).concat(shown().slice(4, 6))).toEqual(["", "", ""]);
  expect(
    within(card()).getByText("The vendor typed: <b>Abbott Townhomes</b>"),
  ).toBeTruthy();
  const coding = () => [field("Fund").value, field("Account").value];
  await userEvent.selectOptions(field("Association"), ABBOTT.id);
  expect(coding()).toEqual(["operating", account(3)]);
  await userEvent.selectOptions(field("Fund"), "reserve");
  expect(coding()).toEqual(["reserve", ""]);
  await userEvent.selectOptions(field("Account"), account(1));
  await userEvent.selectOptions(field("Association"), BIRCH.id);
  expect(coding()).toEqual(["operating", account(4)]);
  await userEvent.selectOptions(field("Association"), CEDAR_ID);
  expect(coding()).toEqual(["", ""]);
  await userEvent.selectOptions(field("Association"), "");
  expect(coding()).toEqual(["", ""]);
});

// protects=criteria 7 and 9, their page part: Record bill sends one command, `record_vendor_invoice`, once, with the seven fields as the form then shows them, the vendor the session settled, under the key the reading gave; the form then closes, the pane shows the bill, and the count of what waits is asked again, once;
// fails_when=the values the form opened with are sent and not the ones it shows, a field is added or missing, the key is the page's own, a second press or a second command is sent, an amount that cannot be read is sent, or the form stays open;
// no_claim=requests are stubbed; that two people leave one bill is the server's test.
test("Record bill sends the ledger's one command with what the form shows", async () => {
  const invalidated = vi.spyOn(queryClient, "invalidateQueries");
  let release: (response: Response) => void = () => {};
  const { calls, state } = server(
    detail(WAITS),
    () => new Promise<Response>((resolve) => (release = resolve)),
  );
  await openForm(detail(WAITS));
  holdWaiting();
  fireEvent.change(field("Amount"), { target: { value: "12x" } });
  await userEvent.click(button("Record bill"));
  expect(said()).toBe("Write the amount as dollars and cents, as in 1,250.00.");
  expect(calls.filter((call) => call.method === "POST")).toEqual([]);

  await userEvent.selectOptions(field("Association"), BIRCH.id);
  for (const [name, value] of [
    ["Invoice number", " GW-1001-A "],
    ["Invoice date", "2026-12-02"],
    ["Amount", "1,240.00"],
    ["Description", " Mowing, November "],
  ] as const) {
    fireEvent.change(field(name), { target: { value } });
  }
  fireEvent.click(button("Record bill"));
  fireEvent.click(button("Record bill"));
  await waitFor(() => expect(button("Record bill").disabled).toBe(true));
  expect(button("Cancel").disabled).toBe(true);
  expect(said()).toBeNull();
  expect(await sentTo(calls, RECORD_PATH)).toEqual([
    {
      idempotency_key: BILL_KEY,
      payload: {
        association_id: BIRCH.id,
        vendor_id: VENDOR_ID,
        invoice_number: "GW-1001-A",
        invoice_date: "2026-12-02",
        amount_cents: 124_000,
        expense_account_id: account(4),
        description: "Mowing, November",
      },
    },
  ]);
  state.current = detail(RECORDED, {
    bill: bill(RECORDED, { invoice_number: "GW-1001-A" }),
  });
  release(executed({ vendor_invoice_id: "b" }));
  await waitFor(() =>
    expect(document.querySelector(".inbox-record")).toBeNull(),
  );
  expect(pane().querySelector(".recorded-bill dd")?.textContent).toBe(
    "GW-1001-A",
  );
  expect(document.querySelector(".inbox-list")).not.toBeNull();
  await waitFor(() =>
    expect(document.activeElement).toBe(
      screen.getByRole("heading", { level: 2 }),
    ),
  );
  expect(calls.filter((call) => call.method === "POST")).toHaveLength(1);
  expect(waitingIsStale()).toBe(true);
  expect(saidWaitingChanged(invalidated)).toBe(1);
});

// protects=criterion 9: after no answer, `key_reuse_mismatch` and `duplicate` the invoice is asked again before anything more can be sent and the count of what waits with it; where it is then recorded the form closes and the bill is shown, and otherwise the form stays as filled and says which of the three it was;
// fails_when=the form closes on an invoice that still waits, stays open on one that is recorded, loses a value, can send while the invoice is asked, or a sentence differs from the spec's;
// no_claim=requests are stubbed.
test.each([
  [
    "no answer",
    noAnswer,
    "The result is not known. The invoice has been fetched again.",
  ],
  [
    "key_reuse_mismatch",
    () => refusal(409, "key_reuse_mismatch"),
    "Something was already recorded for this invoice. It has been fetched again.",
  ],
  [
    "duplicate",
    () => refusal(409, "duplicate"),
    "This vendor already has an invoice with that number.",
  ],
])("after %s the invoice is asked again first", async (_, answer, words) => {
  for (const recorded of [false, true]) {
    const invalidated = vi.spyOn(queryClient, "invalidateQueries");
    invalidated.mockClear();
    const { seen, state } = server(detail(WAITS), answer);
    const view = await openForm(detail(WAITS));
    fireEvent.change(field("Description"), { target: { value: "Changed" } });
    if (recorded) {
      state.current = detail(RECORDED);
    }
    await userEvent.click(button("Record bill"));
    if (recorded) {
      await waitFor(() =>
        expect(document.querySelector(".inbox-record")).toBeNull(),
      );
      expect(pane().querySelector(".recorded-bill")).not.toBeNull();
      expect(within(pane()).queryByRole("alert")).toBeNull();
    } else {
      await waitFor(() => expect(said()).toBe(words));
      expect(field("Description").value).toBe("Changed");
      expect(button("Record bill").disabled).toBe(false);
    }
    expect(
      seen().filter((one) => one.startsWith(detailOf(WAITS))),
    ).toHaveLength(2);
    expect(saidWaitingChanged(invalidated)).toBe(1);
    view.unmount();
    queryClient.clear();
  }
});

// protects=criterion 9 and "Asking again fails": while the invoice cannot be asked again nothing is sent, from the form or, after Cancel, from the pane, and Try again asks for it;
// fails_when=a second command is sent while the first one's end is not known, or Try again leaves the form open on a recorded invoice;
// no_claim=requests are stubbed.
test("a recording whose invoice could not be asked again blocks everything but Try again", async () => {
  const { calls, state } = server(detail(WAITS), () => {
    state.readFails = true;
    return noAnswer();
  });
  await openForm(detail(WAITS));
  await userEvent.click(button("Record bill"));
  await waitFor(() =>
    expect(said()).toBe(
      "The result is not known. The invoice could not be fetched again.Try again",
    ),
  );
  expect(button("Record bill").disabled).toBe(true);
  fireEvent.submit(card().querySelector("form") as HTMLFormElement);
  await userEvent.click(button("Cancel"));
  for (const name of ["Record the bill", "Return to the vendor"]) {
    expect(
      (within(pane()).getByRole("button", { name }) as HTMLButtonElement)
        .disabled,
    ).toBe(true);
  }
  state.readFails = false;
  state.current = detail(RECORDED);
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Try again" }),
  );
  await waitFor(() =>
    expect(pane().querySelector(".recorded-bill")).not.toBeNull(),
  );
  expect(await sentTo(calls, RECORD_PATH)).toHaveLength(1);
});

// protects=criterion 9: after any other refusal the form stays as filled, says it in the inbox's words, a vendor made inactive among them, and nothing is asked;
// fails_when=a refusal's words differ from the inbox's, a value is lost, the invoice is asked again or the count is said to have changed;
// no_claim=requests are stubbed.
test("any other refusal keeps the form and asks nothing", async () => {
  const invalidated = vi.spyOn(queryClient, "invalidateQueries");
  let answer = () => refusal(403, "forbidden");
  const { calls, seen } = server(detail(WAITS), () => answer());
  await openForm(detail(WAITS));
  const before = seen().length;
  const cases = [
    [403, "forbidden", "Your role cannot do this."],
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
    [409, "vendor_inactive", "That vendor is inactive."],
    [409, "period_closed", "That month is closed."],
    [500, "internal_error", "Could not save. Try again."],
  ] as const;
  for (const [place, [status, code, words]] of cases.entries()) {
    answer = () => refusal(status, code);
    await userEvent.click(button("Record bill"));
    await waitFor(() => expect(said()).toBe(words));
    expect(field("Invoice number").value).toBe("GW-1001");
    expect(seen()).toHaveLength(before + place + 1);
  }
  const keys = (await sentTo(calls, RECORD_PATH)).map(
    (one) => one.idempotency_key,
  );
  expect(new Set(keys)).toEqual(new Set([BILL_KEY]));
  expect(saidWaitingChanged(invalidated)).toBe(0);
});

// protects=M3-6: the choices are the inbox's, with its words for their wait, their failure and a company with no ledger, and Cancel sends nothing and gives the list and the keyboard's place back;
// fails_when=a form with no choices is drawn, a failure cannot be asked again, or Cancel leaves the list away;
// no_claim=requests are stubbed.
test("the form says where its choices are missing, and Cancel closes it", async () => {
  let answer = () => json(500, {});
  const { calls } = stub({
    [detailOf(WAITS)]: () => json(200, detail(WAITS)),
    [OPTIONS]: () => answer(),
  });
  await open(staff("manager"), WAITS);
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Record the bill" }),
  );
  const alert = await within(card()).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the form. Try again");
  answer = () =>
    json(200, { associations: [], vendors: [], default_terms_days: 30 });
  await userEvent.click(within(alert).getByRole("button"));
  expect(
    await within(card()).findByText("No association has a ledger yet."),
  ).toBeTruthy();
  await userEvent.click(button("Cancel"));
  expect(document.querySelector(".inbox-list")).not.toBeNull();
  await waitFor(() =>
    expect(document.activeElement?.textContent).toBe("Record the bill"),
  );
  expect(calls.filter((call) => call.method === "POST")).toEqual([]);
});

// An invoice a vendor sent, open beside the list
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md, "What the staff see"),
// with stubbed answers: what each state shows and offers, to whom, and the
// return with every way it can end. The form that records the bill is held
// by `RecordBill.test.tsx`.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { keyFor } from "../../idempotency";
import { pillClass, VENDOR_SUBMISSION } from "../../states";
import { json } from "../../test/helpers";
import {
  ACTING,
  address,
  BIRCH,
  bill,
  detail,
  detailOf,
  executed,
  holdWaiting,
  idOf,
  LIST,
  noAnswer,
  open,
  pane,
  paneButtons,
  RETURN_PATH,
  ROLES,
  refusal,
  renderPage,
  row,
  saidWaitingChanged,
  sentTo,
  server,
  staff,
  stub,
  waitingIsStale,
} from "./support";

// A fixed day stands in the place of today: the reader's day.
vi.mock("../../times", async (original) => ({
  ...(await original<typeof import("../../times")>()),
  readersDay: () => "2026-12-15",
}));

const WAITS = row(1);
const RETURNED = row(1, "returned");
const RECORDED = row(1, "recorded");
const REASON = "It names another association.";
const OFFERED = ["Record the bill", "Return to the vendor"];

const button = (name: string) =>
  within(pane()).getByRole("button", { name }) as HTMLButtonElement;
const box = () =>
  within(pane()).getByRole("textbox", {
    name: "Reason",
  }) as HTMLTextAreaElement;
const said = () => within(pane()).queryByRole("alert")?.textContent ?? null;
const paragraphs = () =>
  Array.from(pane().querySelectorAll(".submission-next p"), (one) =>
    (one.textContent ?? "").trim(),
  );

async function openReturn(reason = REASON) {
  await userEvent.click(button("Return to the vendor"));
  fireEvent.change(box(), { target: { value: reason } });
}

// protects=M3-6, "What the staff see" and criterion 13: an opened invoice shows what the vendor typed, its text that holds markup as those characters, with its days in words, its state from the one table and the vendor's standing on the reader's day, which blocks nothing;
// fails_when=a value is left out, printed as stored or set as HTML, a typed association is not said to be typed, the reading is asked without the day, or a standing that is not good takes a button away;
// no_claim=the answers are stubbed; the standing's rule is the server's.
test("an opened invoice shows what the vendor typed, as text", async () => {
  const of = row(1, "waiting", {
    vendor: {
      id: "v1",
      name: "Summit Roofing",
      standing: { state: "no_tax_form", soon_days: 30 },
    },
    association: { id: null, name: "<b>Elm</b> Court" },
    invoice_number: "<i>7</i>",
  });
  const { seen } = server(
    detail(of, { description: "<script>alert(1)</script>" }),
    noAnswer,
  );
  await open(staff("accountant"), of);
  expect(seen()).toContain(`${detailOf(of)}?on=2026-12-15`);
  expect(screen.getByRole("heading", { level: 2 }).textContent).toBe(
    "Invoice <i>7</i> from Summit Roofing",
  );
  const names = Array.from(
    pane().querySelectorAll("dt"),
    (one) => one.textContent,
  );
  const values = Array.from(
    pane().querySelectorAll("dd"),
    (one) => one.textContent,
  );
  expect(names.map((name, place) => [name, values[place]])).toEqual([
    ["Vendor", "Summit RoofingNo tax form on file"],
    ["Association", "<b>Elm</b> Courttyped by the vendor"],
    ["Invoice number", "<i>7</i>"],
    ["Invoice date", "Dec 1, 2026"],
    ["Amount", "1,250.00"],
    ["What it was for", "<script>alert(1)</script>"],
    ["Sent", "Dec 5, 2026"],
    ["Status", "To record"],
  ]);
  expect(pane().querySelector("b, i, script")).toBeNull();
  expect(pane().querySelector("dd.pill")?.className).toBe(
    pillClass(VENDOR_SUBMISSION.waiting),
  );
  expect(paneButtons()).toEqual(OFFERED);
});

// protects=M3-6 and criterion 15: one that waits offers both buttons; one that was returned shows its reason, who and the day, and offers the recording alone, beside a line that warns; one the vendor sent again with the same number offers no button, says so and links to the later one; and one that is recorded shows its bill and offers none;
// fails_when=a returned one can be returned again, the warning or the reason is missing, a superseded one can still be recorded, its link leads elsewhere or drops the list's choice, a recorded one offers a button, or a reason with markup is set as HTML;
// no_claim=the answers are stubbed: which submission is the later one is the server's.
test("what is offered follows what became of the invoice", async () => {
  server(detail(WAITS), noAnswer);
  let view = await open(staff("manager"), WAITS);
  expect(paneButtons()).toEqual(OFFERED);
  expect(paragraphs()).toEqual([]);
  view.unmount();
  queryClient.clear();

  server(detail(RETURNED), noAnswer);
  view = await open(staff("manager"), RETURNED);
  expect(paneButtons()).toEqual(["Record the bill"]);
  expect(paragraphs()).toEqual([
    "It names <b>another</b> association.",
    "Returned by Dana Whitcombe on Dec 7, 2026",
    "This was returned on Dec 7, 2026. The vendor may have sent it again under another number.",
  ]);
  expect(pane().querySelector("b")).toBeNull();
  view.unmount();
  queryClient.clear();

  server(detail(RETURNED, { sent_again_as: idOf(2) }), noAnswer);
  view = renderPage(
    staff("manager"),
    `/invoices/from-vendors/${RETURNED.id}?status=returned`,
  );
  await screen.findByRole("heading", { level: 2 });
  expect(paneButtons()).toEqual([]);
  expect(paragraphs()[2]).toMatch(/^The vendor has sent this invoice again\./);
  expect(paragraphs()).toHaveLength(3);
  expect(
    within(pane())
      .getByRole("link", { name: "Open the later one" })
      .getAttribute("href"),
  ).toBe(`/invoices/from-vendors/${idOf(2)}?status=returned`);
  view.unmount();
  queryClient.clear();

  server(detail(RECORDED), noAnswer);
  await open(staff("manager"), RECORDED);
  expect(paneButtons()).toEqual([]);
  expect(pane().querySelectorAll(".recorded-bill dd")).toHaveLength(4);
  expect(pane().querySelectorAll(".submission-differs")).toHaveLength(0);
});

// protects=M3-6: a recorded invoice shows the bill's own number, association, day and amount, with a line for each that differs from what the vendor sent, a typed association compared by its name and a chosen one by its id;
// fails_when=the pane shows the vendor's values as the bill's, a difference has no line, an equal value has one, or a typed name that is the bill's own is called different;
// no_claim=the answers are stubbed; whether a bill finished it is the server's rule.
test("a bill that differs from what was sent says where", async () => {
  const typed = row(1, "recorded", {
    association: { id: null, name: "Birch Hollow Condominiums" },
  });
  server(
    detail(typed, {
      bill: bill(typed, {
        association_id: BIRCH.id,
        association_name: BIRCH.name,
      }),
    }),
    noAnswer,
  );
  const view = await open(staff("manager"), typed);
  expect(pane().querySelectorAll(".submission-differs")).toHaveLength(0);
  view.unmount();
  queryClient.clear();

  server(
    detail(RECORDED, {
      bill: bill(RECORDED, {
        association_id: BIRCH.id,
        association_name: BIRCH.name,
        invoice_number: "GW-1001-A",
        invoice_date: "2026-12-02",
        amount_cents: 124_000,
      }),
    }),
    noAnswer,
  );
  await open(staff("manager"), RECORDED);
  expect(
    Array.from(
      pane().querySelectorAll(".recorded-bill dd"),
      (one) => one.textContent,
    ),
  ).toEqual(["GW-1001-A", BIRCH.name, "Dec 2, 2026", "1,240.00"]);
  expect(
    Array.from(
      pane().querySelectorAll(".submission-differs"),
      (one) => one.textContent,
    ),
  ).toEqual([
    "The invoice number differs: the vendor sent GW-1001.",
    "The association differs: the vendor chose Abbott Townhomes.",
    "The invoice date differs: the vendor sent Dec 1, 2026.",
    "The amount differs: the vendor sent 1,250.00.",
  ]);
});

// protects=criterion 10, its page part: where the server names an email whose proposal waits for the same vendor and number, a line says so and links to that email, and blocks nothing; where it names none there is no line;
// fails_when=the line is missing, leads elsewhere, takes a button away, or stands with no proposal;
// no_claim=the match is the server's, and its test holds it.
test("a proposal of the same bill is named with a link to its email", async () => {
  const EMAIL_ID = "01960000-0000-7000-8000-0000000000e1";
  server(detail(WAITS, { proposed_email_id: EMAIL_ID }), noAnswer);
  const view = await open(staff("manager"), WAITS);
  expect(
    within(pane())
      .getByRole("link", { name: "Open that email" })
      .getAttribute("href"),
  ).toBe(`/invoices/${EMAIL_ID}`);
  expect(paneButtons()).toEqual(OFFERED);
  view.unmount();
  queryClient.clear();
  server(detail(WAITS), noAnswer);
  await open(staff("manager"), WAITS);
  expect(
    within(pane()).queryByRole("link", { name: "Open that email" }),
  ).toBeNull();
});

// protects=M3-6, "A read-only member reads and is offered no button": the three roles that may act are offered the buttons, and the read-only role and a page with no session none, with everything else as it is; the page asks nothing about the session;
// fails_when=a reader is drawn a button, a role that may act is not, or the page asks who is signed in;
// no_claim=that the server refuses the read-only role is the server's test.
test("a reader who may not act is offered no button", async () => {
  for (const user of [...ROLES.map((role) => staff(role)), null]) {
    const { seen } = server(detail(WAITS), noAnswer);
    const view = await open(user, WAITS);
    expect(paneButtons()).toEqual(
      user !== null && ACTING.includes(user.role) ? OFFERED : [],
    );
    expect(pane().querySelectorAll("dd")).toHaveLength(8);
    expect(seen()).toHaveLength(2);
    view.unmount();
    queryClient.clear();
  }
});

// protects=M3-6: an address that names no invoice, and one that holds no id, say "This invoice was not found.", and a read that failed can be asked again;
// fails_when=a 404 or a 422 reads as a failure, or a failure as no invoice;
// no_claim=the answers are stubbed.
test("no such invoice, and one that could not be read", async () => {
  let status = 404;
  stub({
    [detailOf(WAITS)]: () =>
      status === 200 ? json(200, detail(WAITS)) : json(status, {}),
  });
  for (const none of [404, 422]) {
    status = none;
    const view = renderPage(
      staff("manager"),
      `/invoices/from-vendors/${WAITS.id}`,
    );
    expect(await screen.findByText("This invoice was not found.")).toBeTruthy();
    view.unmount();
    queryClient.clear();
  }
  status = 500;
  renderPage(staff("manager"), `/invoices/from-vendors/${WAITS.id}`);
  const alert = await within(pane()).findByRole("alert");
  status = 200;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(await screen.findByRole("heading", { level: 2 })).toBeTruthy();
});

// protects=criterion 8, its page part: "Return to the vendor" asks for a reason and says who reads it; a reason of white space alone is not sent; the press sends `return_vendor_submission` once, with the invoice and the reason without its outer white space, under `keyFor`'s key; the pane then shows the return, the list and the count of what waits are asked again, the count once;
// fails_when=the first press sends, an empty reason is sent or says nothing, a second press sends again, the payload or the key is another, the field takes more than 500 characters, or a reading is left as it was;
// no_claim=requests are stubbed.
test("a return sends one command with its reason, and the pane then shows it", async () => {
  const invalidated = vi.spyOn(queryClient, "invalidateQueries");
  let release: (response: Response) => void = () => {};
  const { calls, seen, state } = server(
    detail(WAITS),
    () => new Promise<Response>((resolve) => (release = resolve)),
  );
  const user = staff("accountant");
  await open(user, WAITS);
  holdWaiting();
  await openReturn(" \n ");
  expect(document.activeElement).toBe(box());
  expect(within(pane()).getByText("The vendor reads this.")).toBeTruthy();
  expect(box().maxLength).toBe(500);
  await userEvent.click(button("Return invoice"));
  expect(said()).toBe("Write a reason of up to 500 characters.");
  expect(await sentTo(calls, RETURN_PATH)).toEqual([]);

  fireEvent.change(box(), { target: { value: `  ${REASON} \n` } });
  fireEvent.click(button("Return invoice"));
  fireEvent.click(button("Return invoice"));
  await waitFor(() => expect(button("Return invoice").disabled).toBe(true));
  const payload = { submission_id: WAITS.id, reason: REASON };
  expect(await sentTo(calls, RETURN_PATH)).toEqual([
    {
      idempotency_key: keyFor(
        {
          userId: user.id,
          command: "return_vendor_submission",
          rowId: WAITS.id,
        },
        payload,
      ),
      payload,
    },
  ]);
  state.current = detail(RETURNED, { reason: REASON });
  release(executed({ return_id: idOf(9) }));
  expect(await within(pane()).findByText(REASON)).toBeTruthy();
  expect(paneButtons()).toEqual(["Record the bill"]);
  expect(said()).toBeNull();
  await waitFor(() =>
    expect(document.activeElement).toBe(
      screen.getByRole("heading", { level: 2 }),
    ),
  );
  await waitFor(() =>
    expect(seen().filter((one) => one.startsWith(`${LIST}?`))).toHaveLength(2),
  );
  expect(waitingIsStale()).toBe(true);
  expect(saidWaitingChanged(invalidated)).toBe(1);
});

// protects=criterion 8, its page part: a return that changed nothing says why in the spec's words and keeps the reason; one refused since the invoice is no longer as shown, and one with no answer, ask the invoice again and then show it as it is;
// fails_when=a refusal's words differ, the reason is lost on a refusal that keeps the form, a refusal that changes nothing asks again, or `already_on_record`, `already_returned` or no answer does not;
// no_claim=requests are stubbed.
test.each([
  [403, "forbidden", "Your role cannot do this.", false],
  [404, "not_found", "This invoice was not found.", false],
  [422, "validation_error", "Write a reason of up to 500 characters.", false],
  [500, "internal_error", "Could not save. Try again.", false],
  [409, "something_else", "Could not save. Try again.", false],
  [
    409,
    "already_on_record",
    "A bill with this number was recorded. It can no longer be returned.",
    true,
  ],
  [409, "already_returned", "Another person returned this already.", true],
  [0, "", "The result is not known. The invoice has been fetched again.", true],
])("a return answered %s %s says why", async (status, code, words, asks) => {
  const invalidated = vi.spyOn(queryClient, "invalidateQueries");
  const { seen, state } = server(detail(WAITS), () =>
    status === 0 ? noAnswer() : refusal(status, code),
  );
  await open(staff("manager"), WAITS);
  await openReturn();
  if (code === "already_on_record") {
    state.current = detail(RECORDED);
  } else if (code === "already_returned") {
    state.current = detail(RETURNED);
  }
  await userEvent.click(button("Return invoice"));
  await waitFor(() => expect(said()).toBe(words));
  expect(seen().filter((one) => one.startsWith(detailOf(WAITS)))).toHaveLength(
    asks ? 2 : 1,
  );
  expect(saidWaitingChanged(invalidated)).toBe(asks ? 1 : 0);
  if (state.current.status === "waiting") {
    expect(box().value).toBe(REASON);
    expect(button("Return invoice").disabled).toBe(false);
  } else {
    expect(pane().querySelector("form")).toBeNull();
    expect(pane().querySelector("dd.pill")?.textContent).toBe(
      VENDOR_SUBMISSION[state.current.status].text,
    );
  }
});

// protects=M3-6, "Asking again fails": after a return, carried out or not known to be, whose invoice could not be asked again, the page says so with Try again, and nothing else can be sent until the invoice is there, also after Cancel;
// fails_when=the sentence differs, the return or the recording can be sent while the invoice is not known, Cancel frees the buttons, or Try again does not show the invoice as it is;
// no_claim=requests are stubbed.
test("a return whose invoice could not be asked again blocks everything but Try again", async () => {
  const { calls, state } = server(detail(WAITS), () => {
    state.readFails = true;
    return executed({ return_id: idOf(9) });
  });
  await open(staff("manager"), WAITS);
  await openReturn();
  await userEvent.click(button("Return invoice"));
  await waitFor(() =>
    expect(said()).toBe(
      "The result is not known. The invoice could not be fetched again.Try again",
    ),
  );
  expect(button("Return invoice").disabled).toBe(true);
  fireEvent.submit(pane().querySelector("form") as HTMLFormElement);
  await userEvent.click(button("Cancel"));
  expect(button("Record the bill").disabled).toBe(true);
  expect(button("Return to the vendor").disabled).toBe(true);
  // Still away: said again, and still blocked.
  await userEvent.click(button("Try again"));
  await waitFor(() => expect(button("Try again").disabled).toBe(false));
  expect(button("Record the bill").disabled).toBe(true);
  state.readFails = false;
  state.current = detail(RETURNED);
  await userEvent.click(button("Try again"));
  await waitFor(() => expect(paneButtons()).toEqual(["Record the bill"]));
  expect(button("Record the bill").disabled).toBe(false);
  expect(said()).toBeNull();
  expect(await sentTo(calls, RETURN_PATH)).toHaveLength(1);
});

// protects=M3-6: a page that is left while a return is on its way still has the count of what waits asked again and shows the invoice anew where it is next opened, and Cancel sends nothing and gives the keyboard's place back;
// fails_when=the count stays as it was, the old invoice is shown from memory, or Cancel sends;
// no_claim=requests are stubbed.
test("a return answered after the page was left is still accounted for", async () => {
  let release: (response: Response) => void = () => {};
  const { calls, state } = server(
    detail(WAITS),
    () => new Promise<Response>((resolve) => (release = resolve)),
  );
  await open(staff("manager"), WAITS);
  holdWaiting();
  await openReturn();
  await userEvent.click(button("Cancel"));
  await waitFor(() =>
    expect(document.activeElement).toBe(button("Return to the vendor")),
  );
  expect(calls.filter((call) => call.method === "POST")).toEqual([]);

  await openReturn();
  await userEvent.click(button("Return invoice"));
  await userEvent.click(screen.getByRole("link", { name: "Close" }));
  expect(address()).toBe("/invoices/from-vendors");
  state.current = detail(RETURNED);
  release(executed({ return_id: idOf(9) }));
  await waitFor(() => expect(waitingIsStale()).toBe(true));
  expect(
    queryClient.getQueryCache().findAll({ queryKey: ["vendor-submission"] }),
  ).toEqual([]);
});

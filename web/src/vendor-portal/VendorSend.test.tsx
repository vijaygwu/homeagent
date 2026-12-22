// The card of this file, test_vendor_sends_an_invoice, which covers every test in it:
// protects=M3-6, the vendor's page (docs/specs/m3-6-a-vendor-sends-an-invoice.md, "What the vendor sees", criteria 4, 5, 12, 13, 15 and 16): a vendor sends an invoice for an association of its list or one it types, is told of each refusal in the spec's words with what it typed kept, sends one press once also where it tries again after no answer, is told what became of it since, and reads what it sent that is no bill yet; an inactive vendor is offered no form;
// fails_when=a sentence differs from the spec's by a letter; the body names a vendor, an id, both associations or neither; an amount that cannot be read is sent; a second press sends again while one is away; an invoice tried again unchanged after no answer has a new `press_id`, or a changed one, one after a refusal or one after a success has an old one; a refusal or no answer clears the form, or one of the three answers of 200 does not; a returned invoice shows no reason; an inactive vendor is offered the form or told to send again; a typed text becomes an element; or a 401 or `login_disabled` ends anywhere but at the company's sign-in;
// no_claim=requests are stubbed, with made-up values typed by the generated schema: that the server refuses, stores a press once and leaves out what is a bill is held by the server's tests. Nothing is seen of how the page looks or of its width: a browser file holds that.
import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import { Root } from "../Root";
import { pillClass, VENDOR_SENT } from "../states";
import {
  json,
  noContent,
  renderAt,
  stubFetch,
  stubLocation,
} from "../test/helpers";
import type {
  VendorMe,
  VendorSubmission,
  VendorSubmissionForm,
  VendorSubmissionList,
} from "./client";
import { VENDOR_SESSION_KEY } from "./session";

type Answer = (request: Request) => Response | Promise<Response>;
type Body = components["schemas"]["VendorPortalSubmissionIn"];

// What the browser remembers is each test's own.
beforeEach(() => {
  window.localStorage.clear();
});

// Made up for these tests.
const VENDOR: VendorMe = {
  vendor: { name: "Birch Landscaping" },
  email: "billing@example.com",
  company: {
    id: "01960000-0000-7000-8000-00000000000a",
    name: "Alder Management",
  },
};

const PAGE = "/vendor-portal/send";
const HOME = "/vendor-portal";
const SIGN_IN = `/vendor-portal/signin/${VENDOR.company.id}`;
const REMEMBERED = "vendor-portal.company";

const CSRF = "GET /api/auth/csrf";
const ME = "GET /api/vendor-portal/me";
const INVOICES = "GET /api/vendor-portal/invoices";
const FORM = "GET /api/vendor-portal/submission-form";
const LIST = "GET /api/vendor-portal/submissions";
const SEND = "POST /api/vendor-portal/submissions";

// The page's words.
const TITLE = "Send an invoice";
const WHAT_IT_IS =
  "Send an invoice to Alder Management. It is not a bill until their staff record it.";
const SENT = "Your invoice was sent to the staff of Alder Management.";
const RECORDED_SINCE =
  "Your invoice had been sent, and the staff of Alder Management have recorded it.";
const RETURNED_SINCE =
  "Your invoice had been sent, and the staff of Alder Management returned it. See below.";
const UNKNOWN =
  "We could not confirm that your invoice was sent. It may or may not have been. Try again without changing it: it will not be sent twice.";
const INACTIVE =
  "Alder Management is not taking invoices from you here. Contact them directly.";
const AMOUNT_NOT_READ =
  "Write the amount as dollars and cents, as in 1,250.00.";
const CHECK_THE_FIELDS =
  "Check the fields: one of them cannot be used as it is.";
const NOT_SENT = "Could not send. Try again.";
const SEND_AGAIN = "Correct it and send it again.";
const LAST_100 = "Only the last 100 are shown.";
const NONE_HERE = "No invoice here.";
const NOT_LOADED = "Could not load. Reload the page to try again.";

const FIRST = "Alder Association 1";
const SECOND = "Alder Association 2";

function formOf(
  associations: string[] = [FIRST, SECOND],
  can_send = true,
): VendorSubmissionForm {
  return { can_send, associations };
}

function item(changes: Partial<VendorSubmission> = {}): VendorSubmission {
  return {
    association_name: FIRST,
    invoice_number: "INV-2001",
    invoice_date: "2025-03-10",
    amount_cents: 125000,
    description: "Repair of the main valve",
    state: "sent",
    reason: null,
    ...changes,
  };
}

const RETURNED = item({
  association_name: "Alder Gardens",
  invoice_number: "INV-2000",
  invoice_date: "2025-03-04",
  amount_cents: 99,
  state: "returned",
  reason: "The amount is not\nthe one agreed.",
});

function listOf(
  items: VendorSubmission[] = [],
  more = false,
): VendorSubmissionList {
  return { items, more };
}

/** Shows the address the router is at, so that a test can read it. */
function Where() {
  return <output data-testid="where">{useLocation().pathname}</output>;
}

function where(): string {
  return screen.getByTestId("where").textContent ?? "";
}

/** Draws the whole app at the page's address for the signed-in vendor,
 * with two associations and nothing sent but for what a test's own routes
 * say. */
function openPage(routes: Record<string, Answer> = {}, path = PAGE) {
  const assign = stubLocation(path);
  const stub = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, VENDOR),
    [FORM]: () => json(200, formOf()),
    [LIST]: () => json(200, listOf()),
    ...routes,
  });
  const view = renderAt(
    path,
    <>
      <Root />
      <Where />
    </>,
  );
  /** The bodies of the invoices sent so far. */
  const bodies = () =>
    Promise.all(
      stub.calls
        .filter(
          (request) =>
            `${request.method} ${new URL(request.url).pathname}` === SEND,
        )
        .map((request) => request.clone().json() as Promise<Body>),
    );
  const count = (call: string) =>
    stub.seen().filter((one) => one === call).length;
  return { ...stub, assign, view, bodies, count };
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

function field(label: string): HTMLInputElement {
  return screen.getByLabelText(label) as HTMLInputElement;
}

async function association(): Promise<HTMLSelectElement> {
  return (await screen.findByLabelText("Association")) as HTMLSelectElement;
}

function choices(select: HTMLSelectElement): string[] {
  return Array.from(select.options).map((option) => option.text);
}

function chosen(select: HTMLSelectElement): string | undefined {
  return select.selectedOptions[0]?.text;
}

function button(): HTMLButtonElement {
  return screen.getByRole("button", {
    name: "Send invoice",
  }) as HTMLButtonElement;
}

const TYPED = {
  "Invoice number": "INV-2001",
  "Invoice date": "2025-03-10",
  Amount: "1,250.00",
  "What it was for": "Repair of the main valve",
};

/** Fill in the form for an association of the list. */
async function fill(
  changes: Partial<typeof TYPED> = {},
  name = FIRST,
): Promise<void> {
  await userEvent.selectOptions(await association(), name);
  for (const [label, value] of Object.entries({ ...TYPED, ...changes })) {
    fireEvent.change(field(label), { target: { value } });
  }
}

/** Press the button and wait until the answer was taken. */
async function press(): Promise<void> {
  await userEvent.click(button());
  await vi.waitFor(() =>
    expect(
      screen.queryByRole<HTMLButtonElement>("button", { name: "Send invoice" })
        ?.disabled ?? false,
    ).toBe(false),
  );
}

/** What the form holds, field by field. */
async function values(): Promise<(string | undefined)[]> {
  return [
    chosen(await association()),
    ...Object.keys(TYPED).map((label) => field(label).value),
  ];
}

const AS_TYPED = [FIRST, ...Object.values(TYPED)];
const CLEARED = ["Choose an association", "", "", "", ""];

/** Long enough for a request that was going to be made to have been made. */
function settled(): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, 25);
  });
}

const conflict =
  (error: string): Answer =>
  () =>
    json(409, { error });
const noAnswer: Answer = () => {
  throw new TypeError("Failed to fetch");
};

// --- The page and its form ----------------------------------------------------

test("the vendor's first page links to the form above its figures, and the form's page says what a sent invoice is and leads back", async () => {
  const { assign, seen } = openPage(
    {
      [INVOICES]: () =>
        json(200, {
          summary: {
            received: { count: 0, cents: 0 },
            approved: { count: 0, cents: 0 },
            paid: { count: 0, cents: 0 },
            days_to_pay: null,
          },
          items: [],
          next_cursor: null,
        }),
    },
    HOME,
  );
  const link = await screen.findByRole("link", { name: TITLE });
  expect(link.getAttribute("href")).toBe(PAGE);
  const figures = main().querySelector(".invoice-figures") as Element;
  expect(
    link.compareDocumentPosition(figures) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  await userEvent.click(link);

  expect(
    await screen.findByRole("heading", { name: TITLE, level: 1 }),
  ).toBeTruthy();
  expect(where()).toBe(PAGE);
  expect(within(main()).getByText(WHAT_IT_IS)).toBeTruthy();
  expect(
    within(main()).getByRole("heading", { name: "Not recorded yet" }),
  ).toBeTruthy();
  expect(await within(main()).findByText(NONE_HERE)).toBeTruthy();
  await association();
  await settled();
  expect(
    seen()
      .filter((call) => call === FORM || call === LIST)
      .sort(),
  ).toEqual([FORM, LIST]);
  await userEvent.click(
    screen.getByRole("link", { name: "Back to your invoices" }),
  );
  expect(where()).toBe(HOME);
  expect(assign).not.toHaveBeenCalled();
});

test("the form offers the names of the list and Another association, which alone opens a field for a name; none is chosen for the vendor", async () => {
  openPage();
  const select = await association();
  expect(choices(select)).toEqual([
    "Choose an association",
    FIRST,
    SECOND,
    "Another association",
  ]);
  expect(chosen(select)).toBe("Choose an association");
  expect(screen.queryByLabelText("Name of the association")).toBeNull();
  await userEvent.selectOptions(select, "Another association");
  expect(field("Name of the association").maxLength).toBe(200);
  await userEvent.selectOptions(select, SECOND);
  expect(screen.queryByLabelText("Name of the association")).toBeNull();
  expect(field("Invoice number").maxLength).toBe(100);
  expect(field("Invoice date").type).toBe("date");
  expect(field("What it was for").maxLength).toBe(200);
});

test("an association chosen is sent as chosen and one typed as typed, exactly one of the two, with no id and no vendor", async () => {
  // An association may be named as the page's own choice is.
  const names = [FIRST, "Another association"];
  const { bodies, view } = openPage({
    [FORM]: () => json(200, formOf(names)),
    [SEND]: () => json(200, item()),
  });
  await fill({
    "Invoice number": "  INV-2001 ",
    "What it was for": " Repair of the main valve  ",
  });
  await press();
  expect(await screen.findByText(SENT)).toBeTruthy();
  const select = await association();
  await fill();
  // The second of the list, and not the choice under it.
  fireEvent.change(select, { target: { value: select.options[2]?.value } });
  expect(screen.queryByLabelText("Name of the association")).toBeNull();
  await press();
  await fill();
  fireEvent.change(select, { target: { value: select.options[3]?.value } });
  fireEvent.change(field("Name of the association"), {
    target: { value: " Alder Gardens " },
  });
  await press();

  const [first, second, third] = await bodies();
  const rest = {
    press_id: expect.stringMatching(/^[0-9a-f-]{36}$/),
    invoice_number: "INV-2001",
    invoice_date: "2025-03-10",
    amount_cents: 125000,
    description: "Repair of the main valve",
  };
  expect(first).toEqual({ ...rest, association_name: FIRST });
  expect(second).toEqual({ ...rest, association_name: "Another association" });
  expect(third).toEqual({ ...rest, other_association: "Alder Gardens" });
  view.unmount();
  queryClient.clear();

  // With no bill yet, only the second is offered, and its field stands open.
  const none = openPage({
    [FORM]: () => json(200, formOf([])),
    [SEND]: () => json(200, item()),
  });
  expect(choices(await association())).toEqual(["Another association"]);
  await fill({}, "Another association");
  fireEvent.change(field("Name of the association"), {
    target: { value: "Alder Gardens" },
  });
  await press();
  expect(await none.bodies()).toEqual([
    { ...rest, other_association: "Alder Gardens" },
  ]);
  expect(field("Name of the association").value).toBe("");
});

test("an amount the page cannot read, and a field of white space, send nothing and keep what was typed", async () => {
  const { bodies } = openPage();
  for (const amount of ["12.5", "1.250,00", "abc", "0", "-5.00"]) {
    await fill({ Amount: amount });
    await press();
    expect(screen.getByRole("alert").textContent, amount).toBe(AMOUNT_NOT_READ);
    expect(field("Amount").getAttribute("aria-invalid")).toBe("true");
    expect(field("Amount").value).toBe(amount);
  }
  for (const label of ["Invoice number", "What it was for"] as const) {
    await fill({ [label]: "   " });
    await press();
    expect(screen.getByRole("alert").textContent, label).toBe(CHECK_THE_FIELDS);
  }
  // A field left empty is asked for by the browser itself.
  await fill();
  for (const control of main().querySelectorAll("input, select")) {
    expect((control as HTMLInputElement).required).toBe(true);
  }
  await settled();
  expect(await bodies()).toEqual([]);
});

// --- Sending ------------------------------------------------------------------

test("while an invoice is away it cannot be sent again or changed; sent, the form is cleared, the page says so and the list is asked again", async () => {
  let answer: ((response: Response) => void) | undefined;
  let stored = false;
  const { bodies, count } = openPage({
    [LIST]: () => json(200, listOf(stored ? [item()] : [])),
    [SEND]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  await fill();
  const form = button().closest("form") as HTMLFormElement;
  // Two at once, before the page is drawn again, and one after.
  fireEvent.submit(form);
  fireEvent.submit(form);
  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(button().disabled).toBe(true);
  expect((await association()).disabled).toBe(true);
  for (const label of Object.keys(TYPED)) {
    expect(field(label).readOnly, label).toBe(true);
  }
  fireEvent.submit(form);
  await settled();
  expect(await bodies()).toHaveLength(1);
  expect(count(LIST)).toBe(1);

  stored = true;
  answer?.(json(200, item()));
  expect((await screen.findByText(SENT)).getAttribute("role")).toBe("status");
  expect(await values()).toEqual(CLEARED);
  expect(button().disabled).toBe(false);
  expect(await screen.findByText("INV-2001")).toBeTruthy();
  expect(count(LIST)).toBe(2);
});

test("no answer keeps the values and says the invoice may have been sent; tried again unchanged it goes under the same press, and changed under another", async () => {
  let fails = true;
  const { bodies } = openPage({
    [SEND]: (request) => (fails ? noAnswer(request) : json(200, item())),
  });
  await fill();
  await press();
  expect(screen.getByRole("alert").textContent).toBe(UNKNOWN);
  expect(await values()).toEqual(AS_TYPED);
  await press();
  // Each of the five values makes it another invoice.
  await fill({}, SECOND);
  await press();
  await fill({ "Invoice number": "INV-2002" });
  await press();
  await fill({ "Invoice date": "2025-03-11" });
  await press();
  await fill({ Amount: "1,250.01" });
  await press();
  await fill({ "What it was for": "Another repair" });
  await press();
  // Back to the first, which may have been stored. The amount is the same
  // one, written another way.
  fails = false;
  await fill({ Amount: "$1250" });
  await press();
  expect(screen.getByText(SENT)).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  // The same values once more, after they were answered as sent.
  await fill();
  await press();

  const presses = (await bodies()).map((body) => body.press_id);
  expect(presses).toHaveLength(9);
  const [first, again, ...others] = presses;
  const after = others.pop();
  const back = others.pop();
  expect(again).toBe(first);
  expect(back).toBe(first);
  expect(new Set([first, ...others, after]).size).toBe(7);
});

test("tried again after no answer, an invoice the staff acted on since clears the form and says what became of it", async () => {
  for (const [state, line] of [
    ["sent", SENT],
    ["recorded", RECORDED_SINCE],
    ["returned", RETURNED_SINCE],
  ] as const) {
    let first = true;
    const { bodies, count, view } = openPage({
      [SEND]: (request) => {
        if (first) {
          first = false;
          return noAnswer(request);
        }
        return json(
          200,
          item({ state, reason: state === "returned" ? "Not ours." : null }),
        );
      },
    });
    await fill();
    await press();
    expect(screen.getByRole("alert").textContent, state).toBe(UNKNOWN);
    await press();
    expect((await within(main()).findByRole("status")).textContent, state).toBe(
      line,
    );
    expect(await values(), state).toEqual(CLEARED);
    expect(screen.queryByRole("alert"), state).toBeNull();
    const [one, two] = await bodies();
    expect(two, state).toEqual(one);
    await vi.waitFor(() => expect(count(LIST), state).toBe(2));
    view.unmount();
    queryClient.clear();
  }
});

test("each refusal has its line, keeps every typed value, and the next press is a new one", async () => {
  const refusals: [string, Answer, string][] = [
    [
      "date_in_the_future",
      conflict("date_in_the_future"),
      "The invoice date is in the future.",
    ],
    [
      "not_your_association",
      conflict("not_your_association"),
      "Choose the association again, or choose Another association and type its name.",
    ],
    [
      "already_on_record",
      conflict("already_on_record"),
      "Alder Management already has an invoice with this number from you.",
    ],
    [
      "already_sent",
      conflict("already_sent"),
      "You have already sent an invoice with this number. It is waiting for the staff.",
    ],
    [
      "too_many_today",
      conflict("too_many_today"),
      "You have sent twenty invoices today. You can send more tomorrow, or contact Alder Management directly.",
    ],
    [
      "key_reuse_mismatch",
      conflict("key_reuse_mismatch"),
      "This form was already sent with other values. Check the list below before you send it again.",
    ],
    ["another code", conflict("not_found"), NOT_SENT],
    ["a 422", () => json(422, { detail: [] }), CHECK_THE_FIELDS],
  ];
  for (const [which, answer, line] of refusals) {
    const { bodies, view } = openPage({ [SEND]: answer });
    await fill();
    await press();
    expect((await screen.findByRole("alert")).textContent, which).toBe(line);
    expect(await values(), which).toEqual(AS_TYPED);
    expect(within(main()).queryByRole("status"), which).toBeNull();
    expect(where(), which).toBe(PAGE);
    await press();
    const [first, second] = await bodies();
    expect(second?.press_id, which).not.toBe(first?.press_id);
    view.unmount();
    queryClient.clear();
  }
});

test("any other answer says that the invoice could not be sent, keeps the values and the press, and a refused token is asked for again", async () => {
  const failures: [string, Answer, number][] = [
    ["a 500", () => json(500, { detail: "internal error" }), 1],
    ["a 502", () => new Response("<h1>Bad</h1>", { status: 502 }), 1],
    ["no token", () => new Response("<h1>No</h1>", { status: 403 }), 2],
  ];
  for (const [which, answer, cookies] of failures) {
    const { bodies, count, view } = openPage({ [SEND]: answer });
    await fill();
    await press();
    expect((await screen.findByRole("alert")).textContent, which).toBe(
      NOT_SENT,
    );
    expect(await values(), which).toEqual(AS_TYPED);
    expect(count(CSRF), which).toBe(cookies);
    await press();
    const [first, second] = await bodies();
    expect(second, which).toEqual(first);
    view.unmount();
    queryClient.clear();
  }
});

test("after not_your_association the associations are asked again, and one that left the list is no choice any more", async () => {
  let names = [FIRST, SECOND];
  const { count } = openPage({
    [FORM]: () => json(200, formOf(names)),
    [SEND]: () => {
      names = ["Alder Association One", SECOND];
      return conflict("not_your_association")(new Request("http://x.test"));
    },
  });
  await fill();
  await press();
  await vi.waitFor(async () =>
    expect(choices(await association())).toEqual([
      "Choose an association",
      "Alder Association One",
      SECOND,
      "Another association",
    ]),
  );
  expect(count(FORM)).toBe(2);
  expect(await values()).toEqual([
    "Choose an association",
    ...AS_TYPED.slice(1),
  ]);
  expect(screen.getByRole("alert").textContent).toContain(
    "Choose the association again",
  );
});

// --- An inactive vendor -------------------------------------------------------

test("an inactive vendor reads why in the form's place and keeps its list, without the words to send again", async () => {
  openPage({
    [FORM]: () => json(200, formOf([FIRST], false)),
    [LIST]: () => json(200, listOf([item(), RETURNED])),
  });
  expect(await screen.findByText(INACTIVE)).toBeTruthy();
  expect(await screen.findByText("INV-2000")).toBeTruthy();
  expect(main().querySelector(".invoice-reason")?.textContent).toBe(
    RETURNED.reason,
  );
  expect(screen.queryByText(SEND_AGAIN)).toBeNull();
  expect(main().querySelector("form")).toBeNull();
  expect(screen.queryByRole("button", { name: "Send invoice" })).toBeNull();
});

test("a vendor made inactive while the form stands open reads why after the press, also where the form cannot be asked again", async () => {
  for (const again of [
    () => json(200, formOf([FIRST], false)),
    () => json(500, { detail: "no" }),
  ]) {
    let refused = false;
    const { view } = openPage({
      [FORM]: () => (refused ? again() : json(200, formOf())),
      [LIST]: () => json(200, listOf([RETURNED])),
      [SEND]: () => {
        refused = true;
        return json(409, { error: "vendor_inactive" });
      },
    });
    await fill();
    expect(await screen.findByText(SEND_AGAIN)).toBeTruthy();
    expect(screen.queryByText(INACTIVE)).toBeNull();
    await userEvent.click(button());
    expect(await screen.findByText(INACTIVE)).toBeTruthy();
    await settled();
    expect(main().querySelector("form")).toBeNull();
    expect(screen.getByText("INV-2000")).toBeTruthy();
    expect(screen.queryByText(SEND_AGAIN)).toBeNull();
    view.unmount();
    queryClient.clear();
  }
});

// --- What is not recorded yet -------------------------------------------------

test("each invoice of the list shows its number, association, day, amount and state, in the order sent; a returned one its reason and what to do", async () => {
  const { view } = openPage({
    [LIST]: () => json(200, listOf([item(), RETURNED])),
  });
  const list = await screen.findByRole("list");
  await association();
  expect(
    within(list)
      .getAllByRole("listitem")
      .map((one) =>
        Array.from(one.querySelectorAll("p")).map((line) => line.textContent),
      ),
  ).toEqual([
    ["INV-2001 Sent", FIRST, "Mar 10, 2025, 1,250.00"],
    [
      "INV-2000 Returned",
      "Alder Gardens",
      "Mar 4, 2025, 0.99",
      "The amount is not\nthe one agreed.",
      SEND_AGAIN,
    ],
  ]);
  // A pill holds its state and nothing else, by the table of states.
  expect(
    Array.from(list.querySelectorAll(".pill")).map((pill) => [
      pill.className,
      pill.textContent,
    ]),
  ).toEqual([
    [pillClass(VENDOR_SENT.sent), "Sent"],
    [pillClass(VENDOR_SENT.returned), "Returned"],
  ]);
  expect(pillClass(VENDOR_SENT.sent)).toBe("pill blue");
  expect(pillClass(VENDOR_SENT.returned)).toBe("pill amber");
  expect(screen.queryByText(LAST_100)).toBeNull();
  view.unmount();
  queryClient.clear();

  openPage({ [LIST]: () => json(200, listOf([item()], true)) });
  expect(await screen.findByText(LAST_100)).toBeTruthy();
});

test("a text that holds markup is shown as its text", async () => {
  const markup = '<img src="x"><b>bold</b>';
  openPage({
    [FORM]: () => json(200, formOf([markup])),
    [LIST]: () =>
      json(
        200,
        listOf([
          { ...RETURNED, association_name: markup, reason: markup },
          item({ invoice_number: markup }),
        ]),
      ),
  });
  // The choice, the association, the reason and the number.
  await association();
  await vi.waitFor(() => expect(screen.getAllByText(markup)).toHaveLength(4));
  expect(main().querySelector("img, b")).toBeNull();
});

test("a form that could not be read leaves the list, and a list that could not be read leaves the form", async () => {
  const { view } = openPage({
    [FORM]: () => json(500, { detail: "no" }),
    [LIST]: () => json(200, listOf([item()])),
  });
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(await screen.findByText("INV-2001")).toBeTruthy();
  expect(main().querySelector("form")).toBeNull();
  view.unmount();
  queryClient.clear();

  // The first reading of the list fails, and later the one after a press.
  let fails = true;
  openPage({
    [LIST]: () =>
      fails ? json(500, { detail: "no" }) : json(200, listOf([RETURNED])),
    [SEND]: () => json(200, item()),
  });
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(screen.queryByText(NONE_HERE)).toBeNull();
  fails = false;
  await fill();
  await press();
  expect(await screen.findByText("INV-2000")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  fails = true;
  await fill();
  await press();
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(screen.getByText("INV-2000")).toBeTruthy();
  expect(screen.getByText(SENT)).toBeTruthy();
});

// --- Coming and going ---------------------------------------------------------

test("a 401 of the form, of the list and of a press, and login_disabled, each lead to the company's sign-in with nothing left cached", async () => {
  const signedOut = () => json(401, { detail: "Unauthorized" });
  const cases: [string, Answer][] = [
    [FORM, signedOut],
    [LIST, signedOut],
    [SEND, signedOut],
    [SEND, conflict("login_disabled")],
  ];
  for (const [route, answer] of cases) {
    window.localStorage.setItem(REMEMBERED, VENDOR.company.id);
    const { assign, count, view } = openPage({ [route]: answer });
    if (route === SEND) {
      await fill();
      await userEvent.click(button());
    }
    expect(
      await screen.findByRole("heading", { name: "Sign in" }),
      route,
    ).toBeTruthy();
    expect(where(), route).toBe(SIGN_IN);
    expect(
      queryClient
        .getQueryCache()
        .getAll()
        .map((query) => query.queryKey),
      route,
    ).toEqual([VENDOR_SESSION_KEY]);
    // Leaving asks nothing again.
    expect([count(FORM), count(LIST)], route).toEqual([1, 1]);
    expect(assign, route).not.toHaveBeenCalled();
    view.unmount();
    queryClient.clear();
  }
});

test("a visitor with no session is led to sign in, and nothing of the page is asked", async () => {
  window.localStorage.setItem(REMEMBERED, VENDOR.company.id);
  const { seen } = openPage({
    [ME]: () => json(401, { detail: "Unauthorized" }),
  });
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);
  await settled();
  expect(seen()).toEqual([CSRF, ME]);
});

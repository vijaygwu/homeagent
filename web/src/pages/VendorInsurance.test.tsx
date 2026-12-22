// The card Insurance of a vendor's page (docs/specs/v3-insurance-required.md,
// criteria 17 and 18): the form of a certificate, and the lines under one.
// The card's place on the page, its columns and who is offered its button
// are held by Vendor.test.tsx. Requests are stubbed: a request the test does
// not list fails the test by itself.
import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, Route, Routes } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { ADMIN, json, renderAt, stubFetch } from "../test/helpers";
import { Vendor } from "./Vendor";

// The reader's day, which `today()` of `web/src/today.ts` asks for. A test
// sets its own.
const clock = vi.hoisted(() => ({ day: "2026-12-15" }));
vi.mock("../times", async (original) => ({
  ...(await original<typeof import("../times")>()),
  readersDay: () => clock.day,
}));
beforeEach(() => {
  clock.day = "2026-12-15";
});

type VendorDetail = components["schemas"]["VendorDetailOut"];
type Certificate = components["schemas"]["VendorInsuranceOut"];
type Sent = { idempotency_key: string; payload: Record<string, unknown> };

const VENDOR_ID = "01960000-0000-7000-8000-0000000000e1";
const ANOTHER_ID = "01960000-0000-7000-8000-0000000000e2";
const PAGE = `/vendors/${VENDOR_ID}`;
const DETAIL = `GET /api/vendors/${VENDOR_ID}`;
const PORTAL = `GET /api/vendors/${VENDOR_ID}/portal`;
const RECORD = "/api/commands/record_insurance_certificate";
const EACH = "Amount for each occurrence (optional)";
const TOTAL = "Amount in total (optional)";
const ALSO = "Others insured, one a line (optional)";

const REQUIRED: NonNullable<VendorDetail["requirement"]> = {
  certificate_required: true,
  least_each_cents: 100_000_000,
  least_total_cents: 200_000_000,
};

function harris(more: Partial<VendorDetail> = {}): VendorDetail {
  return {
    id: VENDOR_ID,
    name: "Harris Group",
    trade: "roofing",
    email: "office@harris.example.com",
    phone: "555-0142",
    is_active: true,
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
    standing: null,
    tax_forms: [],
    insurance: [],
    licenses: [],
    by_year: [],
    requirement: null,
    ...more,
  };
}

function certificate(more: Partial<Certificate> = {}): Certificate {
  return {
    id: "01960000-0000-7000-8000-0000000000c1",
    kind: "general_liability",
    carrier: "Alderwick Casualty Mutual",
    policy_number: "DEMO-GL-000001",
    begins_on: "2026-06-01",
    expires_on: "2031-06-01",
    each_occurrence_cents: 100_000_000,
    total_cents: 200_000_000,
    insured_name: "Harris Group",
    also_insured: [],
    name_differs: false,
    state: "in_force",
    ...more,
  };
}

const WORKERS = certificate({
  id: "01960000-0000-7000-8000-0000000000c9",
  kind: "workers_compensation",
  policy_number: "DEMO-WC-000001",
  each_occurrence_cents: null,
  total_cents: null,
});

/** Draws the page for a role, with the answers of the vendor's reading and
 * of the command as the test gives them. */
function draw(
  detail: () => Response | Promise<Response>,
  {
    path = PAGE,
    role = "manager",
    record,
  }: {
    path?: string;
    role?: typeof ADMIN.role;
    record?: () => Response | Promise<Response>;
  } = {},
) {
  const stub = stubFetch({
    [DETAIL]: detail,
    [`GET /api/vendors/${ANOTHER_ID}`]: () => json(500, {}),
    // Never answered here: that card is not what these tests are about.
    [PORTAL]: () => new Promise<Response>(() => {}),
    ...(record === undefined ? {} : { [`POST ${RECORD}`]: record }),
  });
  queryClient.setQueryData(SESSION_KEY, { ...ADMIN, role });
  const view = renderAt(
    path,
    <>
      <Routes>
        <Route path="/vendors/:vendorId" element={<Vendor />} />
      </Routes>
      <Link to={`${PAGE}?year=2024`}>Draw again</Link>
      <Link to={`/vendors/${ANOTHER_ID}`}>Another vendor</Link>
    </>,
  );
  return { ...stub, ...view };
}

async function card(): Promise<HTMLElement> {
  const heading = await screen.findByRole("heading", {
    level: 2,
    name: "Insurance",
  });
  const found = heading.closest("div.table-card");
  expect(found).not.toBeNull();
  return found as HTMLElement;
}

function sentTo(calls: Request[]): Promise<Sent[]> {
  return Promise.all(
    calls
      .filter((request) => new URL(request.url).pathname === RECORD)
      .map((request) => request.clone().json() as Promise<Sent>),
  );
}

const carriedOut = () =>
  json(200, {
    outcome: "executed",
    result: { certificate_ids: [VENDOR_ID] },
    audit_id: "01960000-0000-7000-8000-00000000aaaa",
  });

const refusedWith = (status: number, code: string) => () =>
  json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code: code,
    detail: code,
    audit_id: "01960000-0000-7000-8000-00000000aaaa",
  });

/** The group of one kind of cover on the form. */
function cover(name: string) {
  return within(screen.getByRole("group", { name }));
}

/** Gives a field a value whole, as a browser does when one is chosen. */
function fill(field: HTMLElement, value: string) {
  fireEvent.change(field, { target: { value } });
}

function value(field: HTMLElement): string {
  return (field as HTMLInputElement | HTMLTextAreaElement).value;
}

function submit(): HTMLButtonElement {
  return screen.getByRole("button", {
    name: "Record certificate",
  }) as HTMLButtonElement;
}

/** Opens the form and fills general liability whole, from that first day. */
async function openWithLiability(beginsOn: string) {
  await userEvent.click(
    within(await card()).getByRole("button", { name: "Record a certificate" }),
  );
  fill(screen.getByLabelText("Insured name"), "Harris Group");
  await userEvent.click(
    screen.getByRole("checkbox", { name: "General liability" }),
  );
  const liability = cover("General liability");
  fill(liability.getByLabelText("Carrier"), "Alderwick Casualty Mutual");
  fill(liability.getByLabelText("Policy number"), "DEMO-GL-000001");
  fill(liability.getByLabelText("First day"), beginsOn);
  fill(liability.getByLabelText("Last day"), "2031-06-01");
  return liability;
}

// protects=criterion 17: one press sends one call that holds both kinds of cover, each with its own days, the amounts of general liability as whole cents and those of workers' compensation as null, the insured name and each name of the others insured, one a line; the insured name starts empty;
// fails_when=two calls are sent, a kind or a field is missing or carries the other's value, an amount loses a cent, an empty line becomes a name, or the vendor's own name stands in the field before anybody typed;
// no_claim=the command is answered by the test; that four rows or none are written is the server's test's.
test("one call records both kinds of cover", async () => {
  const { calls } = draw(() => json(200, harris()), { record: carriedOut });
  await userEvent.click(
    within(await card()).getByRole("button", { name: "Record a certificate" }),
  );
  const name = screen.getByLabelText("Insured name");
  expect(value(name)).toBe("");
  await userEvent.type(name, " Bright Roofs LLC ");
  await userEvent.type(
    screen.getByLabelText(ALSO),
    "Alder Management{enter}{enter}  Abbott Townhomes {enter}",
  );
  for (const [kind, number] of [
    ["General liability", "DEMO-GL-000001"],
    ["Workers' compensation", "DEMO-WC-000001"],
  ] as const) {
    await userEvent.click(screen.getByRole("checkbox", { name: kind }));
    const fields = cover(kind);
    fill(fields.getByLabelText("Carrier"), "Alderwick Casualty Mutual");
    fill(fields.getByLabelText("Policy number"), number);
  }
  const liability = cover("General liability");
  fill(liability.getByLabelText("First day"), "2026-06-01");
  fill(liability.getByLabelText("Last day"), "2031-06-01");
  fill(liability.getByLabelText(EACH), "500,000.00");
  fill(liability.getByLabelText(TOTAL), "1000000.01");
  const workers = cover("Workers' compensation");
  fill(workers.getByLabelText("First day"), "2026-07-01");
  fill(workers.getByLabelText("Last day"), "2031-07-01");
  // Workers' compensation asks for no amount.
  expect(workers.queryByLabelText(EACH)).toBeNull();
  expect(workers.queryByLabelText(TOTAL)).toBeNull();

  await userEvent.click(submit());
  await screen.findByText("Certificate recorded.");
  expect((await sentTo(calls)).map((sent) => sent.payload)).toEqual([
    {
      vendor_id: VENDOR_ID,
      insured_name: "Bright Roofs LLC",
      also_insured: ["Alder Management", "Abbott Townhomes"],
      covers: [
        {
          kind: "general_liability",
          carrier: "Alderwick Casualty Mutual",
          policy_number: "DEMO-GL-000001",
          begins_on: "2026-06-01",
          expires_on: "2031-06-01",
          each_occurrence_cents: 50_000_000,
          total_cents: 100_000_001,
        },
        {
          kind: "workers_compensation",
          carrier: "Alderwick Casualty Mutual",
          policy_number: "DEMO-WC-000001",
          begins_on: "2026-07-01",
          expires_on: "2031-07-01",
          each_occurrence_cents: null,
          total_cents: null,
        },
      ],
    },
  ]);
});

// protects=criterion 17: a cover whose first day is after the reader's own day is not recorded: the form says when it begins and why, and its button is off; on its first day it is sent. The day an address names, one far ahead or one long past, changes neither;
// fails_when=a cover that begins tomorrow can be sent, one that begins today cannot, the day of the address is taken for today, or the words differ from the spec's;
// no_claim=the reader's day is set by the test: that \`today()\` is the day of the reader's own clock is held by the tests of today.ts.
test.each([PAGE, `${PAGE}?on=2030-01-01`, `${PAGE}?on=2019-01-01`])(
  "a cover is recorded from its first day by the reader's own day, at %s",
  async (path) => {
    clock.day = "2026-12-31";
    const { calls } = draw(() => json(200, harris()), {
      path,
      record: carriedOut,
    });
    const liability = await openWithLiability("2027-01-01");
    const words =
      "This cover begins on Jan 1, 2027. Record it on or after that day: the certificate recorded last is the one that counts.";
    expect(screen.getByText(words)).toBeTruthy();
    expect(submit().disabled).toBe(true);
    // Neither a press nor the Enter key in a field sends it.
    await userEvent.click(submit());
    await userEvent.type(liability.getByLabelText("Carrier"), "{enter}");
    fireEvent.submit(submit().closest("form") as HTMLFormElement);
    expect(await sentTo(calls)).toEqual([]);

    // The next day is its first day.
    clock.day = "2027-01-01";
    fill(liability.getByLabelText("Policy number"), "DEMO-GL-000002");
    await vi.waitFor(() => expect(submit().disabled).toBe(false));
    expect(screen.queryByText(words)).toBeNull();
    await userEvent.click(submit());
    await screen.findByText("Certificate recorded.");
    const sent = await sentTo(calls);
    expect(sent).toHaveLength(1);
    expect(sent[0]?.payload.covers).toMatchObject([
      { begins_on: "2027-01-01", policy_number: "DEMO-GL-000002" },
    ]);
  },
);

// protects=the day is held for each kind that is ticked: workers' compensation that has not begun holds the button too, and once its box is no longer ticked it does not;
// fails_when=only general liability is held to its first day, or a kind that is not sent keeps the button off;
// no_claim=two kinds, one of them begun.
test("a kind that has not begun holds the button while it is ticked", async () => {
  draw(() => json(200, harris()));
  await openWithLiability("2026-12-15");
  expect(submit().disabled).toBe(false);
  const box = screen.getByRole("checkbox", { name: "Workers' compensation" });
  await userEvent.click(box);
  fill(
    cover("Workers' compensation").getByLabelText("First day"),
    "2026-12-16",
  );
  expect(submit().disabled).toBe(true);
  await userEvent.click(box);
  expect(submit().disabled).toBe(false);
});

// protects=what is wrong is said and is not sent: no box ticked, a last day before the first, a text that is no amount, an eleventh name and a name of 201 characters. A total below the amount for each occurrence is asked about in the spec's words and is sent as it is;
// fails_when=one of the five is sent or says nothing, a day is refused that is the first and the last at once, or the total below the amount is refused;
// no_claim=the browser's own hint for an empty required field is not tried.
test("what is wrong is said beside its field, and a low total is only asked about", async () => {
  const { calls } = draw(() => json(200, harris()), { record: carriedOut });
  const inCard = within(await card());
  await userEvent.click(
    inCard.getByRole("button", { name: "Record a certificate" }),
  );
  fill(screen.getByLabelText("Insured name"), "Harris Group");
  await userEvent.click(submit());
  expect(screen.getByText("Tick at least one kind of cover.")).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));

  const liability = await openWithLiability("2026-06-02");
  expect(screen.queryByText("Tick at least one kind of cover.")).toBeNull();
  const last = liability.getByLabelText("Last day");
  fill(last, "2026-06-01");
  expect(
    liability.getByText("The last day is before the first day."),
  ).toBeTruthy();
  expect(last.getAttribute("aria-invalid")).toBe("true");
  await userEvent.click(submit());
  fill(last, "2026-06-02");
  expect(
    screen.queryByText("The last day is before the first day."),
  ).toBeNull();

  await userEvent.type(liability.getByLabelText(EACH), "half a million");
  await userEvent.tab();
  expect(
    liability.getByText(
      "Write the amount as dollars and cents, as in 1,250.00.",
    ),
  ).toBeTruthy();
  await userEvent.click(submit());
  fill(liability.getByLabelText(EACH), "500,000.00");

  const also = screen.getByLabelText(ALSO);
  fill(also, Array.from({ length: 11 }, (_, n) => `Name ${n}`).join("\n"));
  expect(screen.getByText("At most 10 names, one a line.")).toBeTruthy();
  await userEvent.click(submit());
  fill(also, "n".repeat(201));
  expect(screen.getByText("A name has at most 200 characters.")).toBeTruthy();
  await userEvent.click(submit());
  expect(await sentTo(calls)).toEqual([]);

  fill(also, "n".repeat(200));
  fill(liability.getByLabelText(TOTAL), "499,999.99");
  expect(
    screen.getByText(
      "The total is less than the amount for each occurrence. Is that what it says?",
    ),
  ).toBeTruthy();
  await userEvent.click(submit());
  await screen.findByText("Certificate recorded.");
  expect((await sentTo(calls))[0]?.payload.covers).toMatchObject([
    { each_occurrence_cents: 50_000_000, total_cents: 49_999_999 },
  ]);
});

// protects=criterion 17: what was typed is kept through a refusal and through a failure, also where the vendor could not be read again after it; an unchanged form goes again under its key;
// fails_when=a refusal or a lost connection closes or empties the form, a reading that fails takes the form away with the page, or an unchanged form is sent under a new key;
// no_claim=the answers are given by the test.
test("what was typed is kept through a refusal and a failure", async () => {
  let fails = false;
  let answer: (() => Response) | undefined = refusedWith(403, "forbidden");
  const { calls } = draw(() => (fails ? json(500, {}) : json(200, harris())), {
    record: () => {
      if (answer === undefined) {
        throw new TypeError("Failed to fetch");
      }
      return answer();
    },
  });
  const liability = await openWithLiability("2026-06-01");
  fill(liability.getByLabelText(EACH), "500,000.00");
  fill(screen.getByLabelText(ALSO), "Alder Management");
  const typed = () => [
    value(screen.getByLabelText("Insured name")),
    value(screen.getByLabelText(ALSO)),
    ...["Carrier", "Policy number", "First day", "Last day", EACH].map(
      (label) => value(cover("General liability").getByLabelText(label)),
    ),
  ];
  const expected = [
    "Harris Group",
    "Alder Management",
    "Alderwick Casualty Mutual",
    "DEMO-GL-000001",
    "2026-06-01",
    "2031-06-01",
    "500,000.00",
  ];
  expect(typed()).toEqual(expected);

  await userEvent.click(submit());
  await screen.findByText("Your role cannot do this.");
  expect(typed()).toEqual(expected);
  answer = refusedWith(422, "validation_error");
  await userEvent.click(submit());
  await screen.findByText("Could not save. Try again.");
  expect(typed()).toEqual(expected);

  // No answer, and then no reading of the vendor either.
  answer = undefined;
  fails = true;
  await userEvent.click(submit());
  await screen.findByText(
    "The result is not known. The page has been read again.",
  );
  await screen.findByText(/Could not load the vendor\./);
  expect(typed()).toEqual(expected);

  fails = false;
  answer = carriedOut;
  await userEvent.click(submit());
  await screen.findByText("Certificate recorded.");
  const keys = (await sentTo(calls)).map((sent) => sent.idempotency_key);
  expect(keys).toHaveLength(4);
  expect(new Set(keys).size).toBe(1);
});

/** The lines under each row of the table, by the row's policy number. */
function linesUnder(inCard: HTMLElement): Record<string, (string | null)[]> {
  const found: Record<string, (string | null)[]> = {};
  let number = "";
  for (const row of inCard.querySelectorAll("tbody tr")) {
    if (row.classList.contains("insurance-lines")) {
      found[number] = Array.from(
        row.querySelectorAll("p"),
        (line) => line.textContent,
      );
    } else {
      number = row.children[2]?.textContent ?? "";
      found[number] = [];
    }
  }
  return found;
}

const EACH_BELOW =
  "$500,000.00 for each occurrence. $1,000,000.00 is required.";
const TOTAL_BELOW = "$1,999,999.99 in total. $2,000,000.00 is required.";
const EACH_MISSING =
  "The amount for each occurrence is not recorded. $1,000,000.00 is required.";
const TOTAL_MISSING =
  "The amount in total is not recorded. $2,000,000.00 is required.";
const NAMES =
  "The certificate names Bright Roofs LLC. This vendor is Harris Group.";

// protects=criterion 18: each line under a certificate stands where its condition holds and not otherwise, in the spec's words and order: an amount that is below, an amount that is asked and not recorded, a name that differs and the others who are named;
// fails_when=an amount of exactly what is required has a line, an amount nobody asks for is said to be missing, a line stands with no requirement or for workers' compensation, one amount's line stands for the other, the page compares the names itself, or the order differs;
// no_claim=eleven answers, given by the test: whether two names differ is the server's to say, by \`name_differs\`.
test.each<
  [string, VendorDetail["requirement"], Partial<Certificate>, string[]]
>([
  ["exactly enough", REQUIRED, {}, []],
  [
    "both below",
    REQUIRED,
    { each_occurrence_cents: 50_000_000, total_cents: 199_999_999 },
    [EACH_BELOW, TOTAL_BELOW],
  ],
  [
    "one below and the other not recorded",
    REQUIRED,
    { each_occurrence_cents: null, total_cents: 199_999_999 },
    [TOTAL_BELOW, EACH_MISSING],
  ],
  [
    "neither recorded",
    REQUIRED,
    { each_occurrence_cents: null, total_cents: null },
    [EACH_MISSING, TOTAL_MISSING],
  ],
  [
    "one enough and the other not recorded",
    REQUIRED,
    { total_cents: null },
    [TOTAL_MISSING],
  ],
  [
    "one amount asked, and the other not recorded",
    { ...REQUIRED, least_total_cents: null },
    { total_cents: null },
    [],
  ],
  ["no requirement", null, { each_occurrence_cents: 1, total_cents: null }, []],
  [
    "none required",
    {
      certificate_required: false,
      least_each_cents: null,
      least_total_cents: null,
    },
    { each_occurrence_cents: 1, total_cents: null },
    [],
  ],
  [
    "another name, and others named",
    null,
    {
      insured_name: "Bright Roofs LLC",
      name_differs: true,
      also_insured: ["Alder Management", "Abbott Townhomes"],
    },
    [NAMES, "Also insured: Alder Management, Abbott Townhomes."],
  ],
  [
    "a name written otherwise that the server holds for the same",
    REQUIRED,
    { insured_name: "HARRIS GROUP, INC." },
    [],
  ],
  [
    "everything at once",
    REQUIRED,
    {
      each_occurrence_cents: 50_000_000,
      total_cents: null,
      insured_name: "Bright Roofs LLC",
      name_differs: true,
      also_insured: ["Alder Management"],
    },
    [EACH_BELOW, TOTAL_MISSING, NAMES, "Also insured: Alder Management."],
  ],
])(
  "the lines under a certificate: %s",
  async (_name, requirement, more, lines) => {
    draw(() =>
      json(
        200,
        harris({
          requirement,
          insurance: [
            certificate(more),
            // What a newer certificate replaced says nothing more.
            certificate({
              ...more,
              id: "01960000-0000-7000-8000-0000000000c0",
              policy_number: "DEMO-GL-000000",
              state: "replaced",
            }),
            // Workers' compensation is held to no amount.
            WORKERS,
          ],
        }),
      ),
    );
    expect(linesUnder(await card())).toEqual({
      "DEMO-GL-000001": lines,
      "DEMO-GL-000000": [],
      "DEMO-WC-000001": [],
    });
  },
);

const NONE_ON_FILE = "No certificate on file.";
const MISSING = "No general liability certificate is on file. One is required.";
const NO_WORKERS = "No workers' compensation certificate is on file.";

// protects=criterion 18: what the card says of a certificate that is not there: that general liability is missing only where one is required, that workers' compensation is missing in plain words and with no mark, and "No certificate on file." only where there is none and none is required;
// fails_when=a line stands where its condition does not hold, two of them say the same thing twice, or the line of workers' compensation carries a mark;
// no_claim=eight answers, given by the test.
test.each<[string, boolean | null, Certificate[], string[]]>([
  ["nothing, and no requirement", null, [], [NONE_ON_FILE]],
  ["nothing, and none required", false, [], [NONE_ON_FILE]],
  ["nothing, and one required", true, [], [MISSING, NO_WORKERS]],
  ["liability alone", null, [certificate()], [NO_WORKERS]],
  ["liability alone, required", true, [certificate()], [NO_WORKERS]],
  ["workers' compensation alone", null, [WORKERS], []],
  ["workers' compensation alone, required", true, [WORKERS], [MISSING]],
  ["both, required", true, [certificate(), WORKERS], []],
])("what is not on file: %s", async (_name, asked, insurance, lines) => {
  draw(
    () =>
      json(
        200,
        harris({
          insurance,
          requirement:
            asked === null
              ? null
              : {
                  certificate_required: asked,
                  least_each_cents: null,
                  least_total_cents: null,
                },
        }),
      ),
    { role: "read_only" },
  );
  const found = await card();
  expect(
    Array.from(
      found.querySelectorAll(":scope > p"),
      (line) => line.textContent,
    ),
  ).toEqual(lines);
  expect(found.querySelector(".pill")).toBeNull();
  // A read-only member has no button.
  expect(within(found).queryByRole("button")).toBeNull();
});

// protects=criterion 18: every name on a certificate, and the vendor's own, is shown as text, whatever it holds;
// fails_when=a \`<b>\` or an \`<img>\` in a name becomes an element of the page;
// no_claim=three names; the carrier's is held by Vendor.test.tsx.
test("a name that holds markup is shown as text", async () => {
  const { container } = draw(() =>
    json(
      200,
      harris({
        name: "Harris <b>Group</b>",
        insurance: [
          certificate({
            insured_name: "<img src=x onerror=alert(1)>",
            name_differs: true,
            also_insured: ["<b>Alder</b> Management"],
          }),
        ],
      }),
    ),
  );
  expect(linesUnder(await card())["DEMO-GL-000001"]).toEqual([
    "The certificate names <img src=x onerror=alert(1)>. This vendor is Harris <b>Group</b>.",
    "Also insured: <b>Alder</b> Management.",
  ]);
  expect(container.querySelector("b, img")).toBeNull();
});

// protects=a form that is open keeps what was typed while the page is read again under it, also when the reader's day turns and the vendor is asked for with another day;
// fails_when=the page goes back to its loading line and the form is lost with it;
// no_claim=the day turns by a line of the test, and the page is drawn again by a link of the test.
test("a form that is open stands while the reader's day turns", async () => {
  let release: ((response: Response) => void) | undefined;
  let asked = 0;
  const { seen } = draw(() => {
    asked += 1;
    return asked === 1
      ? json(200, harris())
      : new Promise<Response>((resolve) => {
          release = resolve;
        });
  });
  await openWithLiability("2026-06-01");
  clock.day = "2026-12-16";
  // The page is drawn again, here by another part of its address.
  await userEvent.click(screen.getByRole("link", { name: "Draw again" }));
  const vendors = () => seen().filter((request) => request !== PORTAL);
  await vi.waitFor(() =>
    expect(vendors()).toEqual([
      `${DETAIL}?on=2026-12-15`,
      `${DETAIL}?on=2026-12-16`,
    ]),
  );
  // While the second is waited for, and once it is there.
  expect(value(screen.getByLabelText("Insured name"))).toBe("Harris Group");
  await vi.waitFor(() => expect(release).toBeDefined());
  release?.(json(200, harris({ phone: "555-0199" })));
  await screen.findByText(/555-0199/);
  expect(value(screen.getByLabelText("Insured name"))).toBe("Harris Group");
});

// protects=a form that is open keeps what was typed where the day turns and the vendor cannot be read for the new day: the page stands as it was read last, with the failure said above it, and a later reading takes its place;
// fails_when=the failed reading takes the page and the open form away, nothing says that it failed, the earlier vendor stays once a reading succeeds, or another vendor's page shows this one where its own reading fails;
// no_claim=the day turns by a line of the test, and the page is drawn again by a link of the test.
test("a form that is open stands where the reading for the new day fails", async () => {
  let fails = false;
  draw(() =>
    fails
      ? json(500, {})
      : json(200, harris({ phone: clock.day.replaceAll("-", "") })),
  );
  await openWithLiability("2026-06-01");
  fails = true;
  clock.day = "2026-12-16";
  await userEvent.click(screen.getByRole("link", { name: "Draw again" }));
  const alert = await screen.findByText(/Could not load the vendor\./);
  expect(value(screen.getByLabelText("Insured name"))).toBe("Harris Group");
  expect(
    value(cover("General liability").getByLabelText("Policy number")),
  ).toBe("DEMO-GL-000001");
  expect(screen.getByText(/20261215/)).toBeTruthy();

  fails = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  await screen.findByText(/20261216/);
  expect(screen.queryByText(/Could not load the vendor\./)).toBeNull();
  expect(value(screen.getByLabelText("Insured name"))).toBe("Harris Group");

  // Another vendor whose reading fails shows nothing of this one.
  await userEvent.click(screen.getByRole("link", { name: "Another vendor" }));
  await screen.findByText(/Could not load the vendor\./);
  expect(screen.queryByText("Harris Group")).toBeNull();
  expect(screen.queryByLabelText("Insured name")).toBeNull();
});

// protects=a sentence that ends in a name has one dot at its end, also where the name brings its own;
// fails_when=a line under a certificate reads "Inc..";
// no_claim=three names that end in a dot, and one of the others insured that stands before another.
test("a name that ends in a dot is followed by no second one", async () => {
  draw(() =>
    json(
      200,
      harris({
        name: "Harris Group Co.",
        insurance: [
          certificate({
            insured_name: "Bright Roofs Inc.",
            name_differs: true,
            also_insured: ["Alder Corp.", "Abbott Ltd."],
          }),
        ],
      }),
    ),
  );
  expect(linesUnder(await card())["DEMO-GL-000001"]).toEqual([
    "The certificate names Bright Roofs Inc. This vendor is Harris Group Co.",
    "Also insured: Alder Corp., Abbott Ltd.",
  ]);
});

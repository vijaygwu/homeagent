// The rule sheet's page (docs/specs/m5-1-association-onboarding.md, "The
// rule sheet"): each state in its words, what each role is offered, and what
// a press sends. Every name and text here is made up.
import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { queryClient } from "../../api/client";
import type { Sheet, SheetRow } from "../../api/onboarding";
import { json } from "../../test/helpers";
import {
  APPROVE,
  APPROVE_PATH,
  executed,
  holdWaiting,
  noAnswer,
  REJECT,
  REJECT_PATH,
  ROLES,
  refusal,
  sentTo,
  staff,
  waitingIsStale,
} from "../owner-emails/support";
import {
  ASK,
  ASK_PATH,
  ASSOCIATION_ID,
  DAY,
  DECLARATION_ID,
  ENTRY,
  FIRST_FINE,
  GRACE,
  given,
  LATE_FEE,
  MARKUP,
  moneyRows,
  OTHER_FINE,
  PROPOSAL_ID,
  proposal,
  RECORD,
  RECORD_PATH,
  REQUEST_ID,
  recorded,
  row,
  sheet,
  show,
  source,
  value,
  waiting,
} from "./support";

const CONFIRM = "Confirm this group: Money owed";
const DISMISS = "Dismiss: Money owed";
const EARLIER_ID = "01960000-0000-7000-8000-0000000000f2";

type Sent = { idempotency_key: string; payload: Record<string, unknown> };
const payloads = async (calls: Request[], path: string) =>
  (await sentTo<Sent>(calls, path)).map((one) => one.payload);

async function ready(): Promise<HTMLElement> {
  await screen.findByText(/These are the rules this sheet holds/);
  return document.querySelector(".rule-sheet") as HTMLElement;
}
function press(name: string) {
  return userEvent.click(screen.getByRole("button", { name }));
}
function buttons(): string[] {
  return screen
    .queryAllByRole("button")
    .map((one) => one.getAttribute("aria-label") ?? one.textContent ?? "");
}
const person = () =>
  screen.getByRole("region", { name: "What needs a person" });
const money = () => screen.getByRole("region", { name: "Money owed" });

const FINES = row("fine_first_cents", {
  place: "person",
  state: "two_answers",
  answers: [
    { value: value("cents", 5000), sources: [FIRST_FINE] },
    { value: value("cents", 2500), sources: [OTHER_FINE] },
  ],
});

// protects=M5-1, "The rule sheet", the table of states: each state of the sheet stands in the spec's words with the one button it has, and a reading that is on its way has none;
// fails_when=a state is worded otherwise, offers another press, or a sheet whose documents changed says something else first;
// no_claim=the sheets are stubbed: which state a request is in is the server tests'.
test("each state of the sheet is said in its words, with its button", async () => {
  const changed = "A document was added since the documents were read.";
  const table: [Partial<Sheet>, string, string[]][] = [
    [
      { state: "asked" },
      "The documents are being read. You can record rules by hand meanwhile.",
      [],
    ],
    [
      { state: "overdue" },
      "Nothing has come back yet. The reader may not be running.",
      ["Ask again"],
    ],
    [{ state: "not_read" }, "The documents could not be read.", ["Ask again"]],
    [
      { state: "too_large" },
      "These documents are too long to read in one go. Record the rules by hand.",
      [],
    ],
    [
      { state: "by_hand" },
      "The documents were not read. Record the rules by hand.",
      [],
    ],
    [{ documents_changed: true }, changed, ["Read again"]],
    [{ state: "documents_changed" }, changed, ["Read again"]],
    [{ state: "by_hand", documents_changed: true }, changed, ["Read again"]],
    [
      { state: "level_changed" },
      "The agent's level was changed while the documents were read.",
      ["Read again"],
    ],
  ];
  for (const [of, words, offered] of table) {
    cleanup();
    queryClient.clear();
    show(sheet({}, of));
    await ready();
    const box = document.querySelector(".rule-sheet-state");
    expect(box?.querySelector("p")?.textContent).toBe(words);
    expect(buttons(), words).toEqual(offered);
  }
});

// protects=M5-1, "The rule sheet": with no document the page says so and leads to the form that adds one;
// fails_when=the link leads elsewhere, or a reading is offered where there is nothing to read;
// no_claim=the sheets are stubbed.
test("before a reading the page shows what there is to read", async () => {
  const none = sheet(
    {},
    { state: "no_documents", documents: [], request: null, read_by: null },
  );
  // Where this copy takes no document the link would lead nowhere.
  const { seen } = show(none, { [ENTRY]: () => json(200, { open: false }) });
  await ready();
  await waitFor(() => expect(seen()).toContain(ENTRY));
  await waitFor(() =>
    expect(
      queryClient.getQueryData(["document-entry", ASSOCIATION_ID]),
    ).toEqual({ open: false }),
  );
  expect(screen.queryByRole("link", { name: "Add a document" })).toBeNull();
  cleanup();
  queryClient.clear();

  show(none);
  const page = await ready();
  await screen.findByRole("link", { name: "Add a document" });
  expect(page.textContent).toContain("No documents are recorded.");
  expect(
    screen.getByRole("link", { name: "Add a document" }).getAttribute("href"),
  ).toBe(`/associations/${ASSOCIATION_ID}/documents?add=document`);
  expect(buttons()).toEqual([]);
});

// protects=M5-1, "The rule sheet": the documents to be read are named by kind, with each kind that is missing;
// fails_when=a document has another kind's name or leads elsewhere, or a missing kind is not said;
// no_claim=the sheet is stubbed.
test("the documents stand by kind, with the kinds that are missing", async () => {
  show(sheet({}, { state: "not_asked", request: null, read_at: null }));
  await ready();
  expect(
    Array.from(document.querySelectorAll(".rule-sheet-documents li")).map(
      (one) => one.textContent,
    ),
  ).toEqual([
    "Declaration: Declaration of Abbott, May 1, 2001",
    "Rules and regulations: Rules of Abbott, Jan 1, 2021",
    "No bylaws are recorded.",
  ]);
  expect(
    screen
      .getByRole("link", { name: "Declaration of Abbott" })
      .getAttribute("href"),
  ).toBe(`/associations/${ASSOCIATION_ID}/documents/${DECLARATION_ID}`);
  expect(buttons()).toEqual(["Read the documents"]);
});

// protects=M5-1, "The rule sheet": an admin and a manager may confirm, change, choose and dismiss; a reader and an accountant see the same sheet with no button, no form and no link that adds;
// fails_when=a button is drawn for a role whose call would be refused, or a role loses a value, a sentence or its link;
// no_claim=what the server refuses is its own tests'.
test.each(ROLES)("what %s is offered", async (role) => {
  const full = sheet(
    {
      money: { rules: moneyRows(), proposal: proposal() },
      fines_and_approvals: { rules: [FINES] },
    },
    {
      earlier_proposals: [{ id: EARLIER_ID, group: "upkeep", read_at: DAY }],
    },
  );
  show(full, {}, staff(role));
  const page = await ready();
  const acts = role === "admin" || role === "manager";
  expect(buttons()).toEqual(
    acts
      ? [
          "Dismiss: Who looks after what",
          "This one stands: $50.00",
          "This one stands: $25.00",
          "Record a value: First fine",
          "Change: Late fee",
          "Change: Grace period",
          CONFIRM,
          DISMISS,
        ]
      : [],
  );
  expect(page.querySelectorAll("form")).toHaveLength(0);
  expect(page.textContent).toContain("A late fee of $25.00 is charged.");
  expect(
    screen
      .getByRole("link", { name: "Declaration 4.3, Assessments: Late Fees" })
      .getAttribute("href"),
  ).toContain(`/documents/${DECLARATION_ID}`);
});

// protects=criterion 21 and "The rule sheet": a row holds its value, its sentence and its section, says how many more sentences say the same, and shows a text that holds markup as text;
// fails_when=markup in a sentence, a heading, a title or a person's own value becomes an element, or the count of the other sentences is wrong;
// no_claim=the sheet is stubbed.
test("a row shows its value, its sentence and markup as text", async () => {
  const quoted = source(MARKUP, { heading: MARKUP, title: MARKUP });
  show(
    sheet({
      money: {
        rules: [
          row("late_fee", {
            state: "found",
            answers: [
              {
                value: value("cents", 2500),
                sources: [quoted, LATE_FEE, FIRST_FINE],
              },
            ],
          }),
          row("overdue_interest_percent", {
            standing: recorded({ value: value("text", MARKUP) }),
          }),
        ],
      },
    }),
  );
  const page = await ready();
  expect(page.querySelector("svg")).toBeNull();
  expect(page.querySelector("blockquote")?.textContent).toBe(MARKUP);
  expect(page.querySelector(".rule-sheet-source")?.textContent).toBe(
    `Rules 8, ${MARKUP} and in 2 more`,
  );
  expect(
    Array.from(page.querySelectorAll(".rule-sheet-value")).map(
      (one) => one.textContent,
    ),
  ).toEqual(["$25.00", MARKUP]);
});

// protects=M5-1, "The rule sheet": a row is read as its name, its value, its sentence, its source and its press, in that order, whatever columns a wide window draws; a group none of whose rules is confirmed says so once, at its head, and in a mixed group each rule says it for itself;
// fails_when=a part of a row is gone or stands in another order, the head and a row both say it, a mixed group says it at its head, or a confirmed rule loses who and when;
// no_claim=the sheets are stubbed; the columns are the style sheet's.
test("a row keeps its order, and an unconfirmed group says so once", async () => {
  const words = "Not confirmed yet.";
  show(waiting());
  await ready();
  const [first] = Array.from(money().querySelectorAll(".rule-sheet-row"));
  expect(
    Array.from(
      first?.querySelectorAll("h3, .rule-sheet-value, blockquote, a, button") ??
        [],
    ).map((one) => one.textContent),
  ).toEqual([
    "Late fee",
    "$25.00",
    "A late fee of $25.00 is charged.",
    "Declaration 4.3, Assessments: Late Fees",
    "Change",
  ]);
  const said = within(money()).getAllByText(words);
  expect(said).toHaveLength(1);
  expect(said[0]?.closest(".rule-sheet-row")).toBeNull();
  cleanup();
  queryClient.clear();

  const [late, grace] = moneyRows() as [SheetRow, SheetRow];
  const standing = recorded({
    value: value("cents", 2500),
    source: LATE_FEE,
    from_reading: true,
  });
  show(sheet({ money: { rules: [{ ...late, standing }, grace] } }));
  await ready();
  const rows = Array.from(
    money().querySelectorAll<HTMLElement>(".rule-sheet-row"),
  );
  expect(rows[0]?.textContent).toContain(
    "Confirmed by Dana Whitcombe on Dec 22, 2026.",
  );
  expect(rows[0]?.textContent).not.toContain(words);
  expect(within(money()).getAllByText(words)).toHaveLength(1);
  expect(rows[1]?.textContent).toContain(words);
});

// protects=M5-1, "What code checks", the table of states: what needs a person stands first and apart in the spec's words, with every sentence, and marks no answer as the likely one; **This one stands** is on each answer and on neither where no value stands;
// fails_when=a state is worded otherwise, a sentence is missing, one answer is drawn otherwise than the other, or a rule nothing was found for is said to be absent from the documents;
// no_claim=which state an answer is in is the server's.
test("what needs a person stands in the spec's words, with its sentences", async () => {
  const open = source("Fines may vary.", { section_number: "8.2" });
  show(
    sheet({
      fines_and_approvals: {
        rules: [
          FINES,
          row("fine_second_cents", {
            place: "person",
            state: "recorded_otherwise",
            answers: [{ value: value("cents", 5000), sources: [FIRST_FINE] }],
            standing: recorded({ value: value("cents", 6000) }),
          }),
          row("fine_later_cents", {
            place: "person",
            state: "not_certain",
            answers: [{ value: value("cents", 7500), sources: [OTHER_FINE] }],
            open: [open],
          }),
          row("hearing_notice_days", {
            place: "person",
            state: "nothing_found",
            open: [open],
          }),
          row("architectural_response_days", {
            place: "person",
            state: "nothing_found",
          }),
        ],
      },
    }),
  );
  await ready();
  const rows = Array.from(
    person().querySelectorAll<HTMLElement>(".rule-sheet-row"),
  );
  const [two, otherwise, uncertain, unchecked, nothing] = rows.map(
    (one) => one.textContent ?? "",
  );
  expect(two).toContain(
    "Rules 8 says a first fine of $50.00. Declaration 9.1 says $25.00.",
  );
  expect(otherwise).toContain(
    "Dana Whitcombe recorded $60.00 on Dec 22, 2026. The documents were read as $50.00.",
  );
  expect(uncertain).toContain(
    "Another sentence may speak of this and could not be checked.",
  );
  expect(uncertain).toContain("Fines may vary.");
  expect(unchecked).toContain(
    "The documents speak of this in a way that could not be checked.",
  );
  expect(unchecked).toContain("Fines may vary.");
  expect(nothing).toContain("Nothing was found.");
  expect(document.body.textContent).not.toContain("do not say");
  const stands = rows.map(
    (one) =>
      within(one).queryAllByRole("button", { name: /^This one stands/ }).length,
  );
  expect(stands).toEqual([2, 2, 1, 0, 0]);
  // Both answers are drawn alike.
  const answers = Array.from(
    rows[0]?.querySelectorAll(".rule-sheet-answer") ?? [],
  );
  expect(new Set(answers.map((one) => one.className)).size).toBe(1);
  // It stands before the groups, and in none of them.
  expect(
    person().compareDocumentPosition(money()) &
      Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  expect(
    screen
      .getByRole("region", { name: "Fines and approvals" })
      .querySelectorAll(".rule-sheet-row"),
  ).toHaveLength(0);
});

// protects=criterion on what needs a person: a rule that needs a person is in no group's press, even where a proposal came to carry one;
// fails_when=a group whose proposal carries such a rule, a rule the group does not show, or a rule whose sentence is not in view offers its one press;
// no_claim=that the server proposes none is its own tests'.
test("a proposal that carries what needs a person cannot be confirmed", async () => {
  const rows = moneyRows();
  const [late, grace] = rows;
  const cases: [string, Sheet][] = [
    [
      "needs a person",
      sheet({
        money: {
          rules: [{ ...late, place: "person" } as SheetRow, grace as SheetRow],
          proposal: proposal(),
        },
      }),
    ],
    [
      "not shown",
      sheet({
        money: { rules: [grace as SheetRow], proposal: proposal() },
      }),
    ],
    [
      "its sentence is not in view",
      sheet({
        money: {
          rules: [{ ...late, answers: [] } as SheetRow, grace as SheetRow],
          proposal: proposal(),
        },
      }),
    ],
    [
      "another sentence stands first",
      sheet({
        money: {
          rules: [
            {
              ...late,
              answers: [
                { value: value("cents", 2500), sources: [GRACE, LATE_FEE] },
              ],
            } as SheetRow,
            grace as SheetRow,
          ],
          proposal: proposal(),
        },
      }),
    ],
    [
      "the same words stand in another section",
      sheet({
        money: {
          rules: [
            {
              ...late,
              answers: [
                {
                  value: value("cents", 2500),
                  sources: [{ ...LATE_FEE, section_number: "7" }],
                },
              ],
            } as SheetRow,
            grace as SheetRow,
          ],
          proposal: proposal(),
        },
      }),
    ],
    [
      "the server says it may not",
      sheet({
        money: { rules: rows, proposal: proposal({ may_confirm: false }) },
      }),
    ],
  ];
  for (const [name, one] of cases) {
    cleanup();
    queryClient.clear();
    show(one);
    await ready();
    expect(buttons(), name).not.toContain(CONFIRM);
    expect(buttons(), name).toContain(DISMISS);
  }
});

// protects=M5-1, "The rule sheet": one press confirms a group by its proposal and nothing else, a second press sends nothing more, and the sheet is read again and shows who confirmed it;
// fails_when=two presses send two calls, the call names anything but the proposal, or the count of what waits is left as it was;
// no_claim=the answers are stubbed.
test("a group is confirmed once, however often it is pressed", async () => {
  holdWaiting();
  const after = sheet({
    money: {
      rules: [
        row("late_fee", {
          state: "found",
          standing: recorded({
            value: value("cents", 2500),
            source: LATE_FEE,
            from_reading: true,
          }),
        }),
      ],
      proposal: proposal({ status: "approved" }),
    },
  });
  let release: (answer: Response) => void = () => {};
  const { calls } = show([waiting(), after], {
    [APPROVE]: () =>
      new Promise<Response>((resolve) => {
        release = resolve;
      }) as unknown as Response,
  });
  await ready();
  const button = screen.getByRole("button", { name: CONFIRM });
  fireEvent.click(button);
  fireEvent.click(button);
  await waitFor(() => expect(button).toHaveProperty("disabled", true));
  release(executed({}));
  await within(money()).findByText(
    "Confirmed by Dana Whitcombe on Dec 22, 2026.",
  );
  expect(await payloads(calls, APPROVE_PATH)).toEqual([
    { proposal_id: PROPOSAL_ID },
  ]);
  expect(await payloads(calls, RECORD_PATH)).toEqual([]);
  expect(buttons()).not.toContain(CONFIRM);
  expect(waitingIsStale()).toBe(true);
});

async function changeLateFee(to: string) {
  await press("Change: Late fee");
  const form = screen.getByRole("form", { name: "Late fee" });
  const field = within(form).getByLabelText("Value");
  await userEvent.clear(field);
  await userEvent.type(field, to);
  return form;
}

// protects=M5-1, "The rule sheet": a value changed in a group that waits is held and shown as not recorded, and the group's press then records all its rules as the person's own call, the changed one with no reading named, and dismisses the proposal;
// fails_when=the press approves the proposal and so records what the person changed, a rule is left out, the changed one names the reading, or the proposal is left waiting;
// no_claim=the answers are stubbed.
test("a group with a changed value is recorded by the person and its proposal dismissed", async () => {
  const { calls } = show(waiting(), { [REJECT]: () => executed({}) });
  await ready();
  const form = await changeLateFee("30.00");
  await userEvent.click(
    within(form).getByRole("button", { name: "Keep this change" }),
  );
  expect(money().textContent).toContain(
    "You changed this. It is recorded when you confirm the group.",
  );
  expect(money().textContent).toContain("Read as $25.00");
  expect(await payloads(calls, RECORD_PATH)).toEqual([]);
  await press(CONFIRM);
  await waitFor(async () =>
    expect(await payloads(calls, REJECT_PATH)).toHaveLength(1),
  );
  const [late, grace] = proposal().rules;
  expect(await payloads(calls, RECORD_PATH)).toEqual([
    {
      association_id: ASSOCIATION_ID,
      rules: [
        { ...late, value: value("cents", 3000), sheet_request_id: null },
        grace,
      ],
    },
  ]);
  expect((await payloads(calls, REJECT_PATH))[0]).toMatchObject({
    proposal_id: PROPOSAL_ID,
  });
  expect(await payloads(calls, APPROVE_PATH)).toEqual([]);
});

// protects=M5-1, "The rule sheet": a change that was kept can be taken back, and the group is then confirmed as it was proposed;
// fails_when=the change is still sent;
// no_claim=the answers are stubbed.
test("a change taken back is not sent", async () => {
  const { calls } = show(waiting(), { [APPROVE]: () => executed({}) });
  await ready();
  const form = await changeLateFee("30.00");
  await userEvent.click(
    within(form).getByRole("button", { name: "Keep this change" }),
  );
  await press("Take the change back: Late fee");
  await press(CONFIRM);
  await waitFor(async () =>
    expect(await payloads(calls, APPROVE_PATH)).toHaveLength(1),
  );
  expect(await payloads(calls, RECORD_PATH)).toEqual([]);
});

// protects=M5-1, "The rule sheet": **This one stands** on an answer sends that value with its first sentence and names the reading; on what a person recorded it sends the same again and names none; each names the row that stood;
// fails_when=another answer's value or sentence is sent, or a person's own value is given to the reading;
// no_claim=the answers are stubbed.
test("one press on an answer records that answer", async () => {
  const standing = recorded({ value: value("cents", 6000) });
  const { calls } = show(
    sheet({
      fines_and_approvals: {
        rules: [
          FINES,
          row("fine_second_cents", {
            place: "person",
            state: "recorded_otherwise",
            answers: [{ value: value("cents", 5000), sources: [FIRST_FINE] }],
            standing,
          }),
        ],
      },
    }),
  );
  await ready();
  await press("This one stands: $25.00");
  await waitFor(async () =>
    expect(await payloads(calls, RECORD_PATH)).toHaveLength(1),
  );
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "This one stands: $60.00" }),
    ).toHaveProperty("disabled", false),
  );
  await press("This one stands: $60.00");
  await waitFor(async () =>
    expect(await payloads(calls, RECORD_PATH)).toHaveLength(2),
  );
  expect(await payloads(calls, RECORD_PATH)).toEqual([
    {
      association_id: ASSOCIATION_ID,
      rules: [given("fine_first_cents", value("cents", 2500), OTHER_FINE)],
    },
    {
      association_id: ASSOCIATION_ID,
      rules: [
        {
          rule: "fine_second_cents",
          value: value("cents", 6000),
          source: null,
          sheet_request_id: null,
          stands_id: standing.id,
        },
      ],
    },
  ]);
});

const EMPTY = sheet({
  money: { rules: [row("late_fee", { kinds: ["cents", "percent"] })] },
});

async function typeOwn(text: string) {
  await press("Record a value: Late fee");
  const form = screen.getByRole("form", { name: "Late fee" });
  await userEvent.selectOptions(
    within(form).getByLabelText("Kind of value"),
    "text",
  );
  await userEvent.type(within(form).getByLabelText(/^In words/), text);
  await userEvent.selectOptions(
    within(form).getByLabelText("The section it rests on"),
    "another",
  );
  await userEvent.selectOptions(
    within(form).getByLabelText("Document"),
    DECLARATION_ID,
  );
  await userEvent.type(within(form).getByLabelText("Section number"), "4.3");
  await userEvent.type(
    within(form).getByLabelText("The sentence, copied whole"),
    "A late fee is charged.",
  );
}
const OWN = "the greater of $25 and 5 percent";

/** What was typed, still in the open form. */
function kept(): (string | undefined)[] {
  const form = screen.getByRole("form", { name: "Late fee" });
  return [
    within(form).getByLabelText<HTMLInputElement>(/^In words/).value,
    within(form).getByLabelText<HTMLInputElement>("Section number").value,
    within(form).getByLabelText<HTMLTextAreaElement>(
      "The sentence, copied whole",
    ).value,
  ];
}
const TYPED = [OWN, "4.3", "A late fee is charged."];

// protects=M5-1, "The rule sheet": what a person typed stands through every refusal and every failure, each refusal says in words which rule it is about, and nothing is said to be recorded;
// fails_when=a field is emptied, a refusal reads as a code, or two codes read alike;
// no_claim=the refusals are stubbed.
test("what was typed is kept through every refusal, in words", async () => {
  const table: [string, string][] = [
    ["changed_meanwhile", "Late fee was recorded by somebody meanwhile"],
    ["wrong_kind", "Late fee cannot have this value"],
    [
      "unknown_source",
      "The section given for Late fee is not in these documents",
    ],
    [
      "replaced_source",
      "An amendment has replaced the section given for Late fee",
    ],
    [
      "false_quotation",
      "The sentence given for Late fee is not a whole sentence of its section",
    ],
    ["value_not_quoted", "The sentence for Late fee does not hold its value"],
    [
      "denial_not_quoted",
      "The sentence for Late fee does not say that no rule is set",
    ],
  ];
  let code = "";
  const { calls } = show(EMPTY, {
    [RECORD]: () => refusal(409, code, `${code}: late_fee`),
  });
  await ready();
  await typeOwn(OWN);
  for (const [name, words] of table) {
    code = name;
    await press("Record it");
    await waitFor(() =>
      expect(
        screen.getAllByRole("alert").map((one) => one.textContent),
      ).toEqual([expect.stringContaining(words)]),
    );
    expect(screen.getByRole("alert").textContent).toMatch(
      /^Nothing was recorded\./,
    );
    expect(kept(), name).toEqual(TYPED);
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Record it" })).toHaveProperty(
        "disabled",
        false,
      ),
    );
  }
  expect((await payloads(calls, RECORD_PATH))[0]).toEqual({
    association_id: ASSOCIATION_ID,
    rules: [
      {
        rule: "late_fee",
        value: value("text", OWN),
        source: {
          document_id: DECLARATION_ID,
          section_number: "4.3",
          quotation: "A late fee is charged.",
        },
        sheet_request_id: null,
        stands_id: null,
      },
    ],
  });
});

// protects=M5-1, "The rule sheet": after a press with no answer the page says that the result is not known, keeps what was typed and sends nothing by itself; where the sheet cannot be read either, every press waits until it was;
// fails_when=the page says that it was recorded or that it was not, a field is emptied, or a second call goes out unasked;
// no_claim=the failures are stubbed.
test("a press with no answer is not called a success or a failure", async () => {
  const { calls } = show(
    [EMPTY, () => new Response(null, { status: 500 }), EMPTY],
    { [RECORD]: noAnswer },
  );
  await ready();
  await typeOwn(OWN);
  await press("Record it");
  const alert = await screen.findByText(
    /The result is not known, and the sheet could not be read again/,
  );
  expect(kept()).toEqual(TYPED);
  expect(screen.getByRole("button", { name: "Record it" })).toHaveProperty(
    "disabled",
    true,
  );
  await userEvent.click(
    within(alert).getByRole("button", { name: "Look again" }),
  );
  await screen.findByText(/nothing of this press shows on it/);
  expect(kept()).toEqual(TYPED);
  expect(screen.getByRole("button", { name: "Record it" })).toHaveProperty(
    "disabled",
    false,
  );
  expect(await payloads(calls, RECORD_PATH)).toHaveLength(1);
  // The same press again is the same call.
  await press("Record it");
  await waitFor(async () =>
    expect(await payloads(calls, RECORD_PATH)).toHaveLength(2),
  );
  const keys = (await sentTo<Sent>(calls, RECORD_PATH)).map(
    (one) => one.idempotency_key,
  );
  expect(new Set(keys).size).toBe(1);
});

// protects=M5-1, "The rule sheet": after a press with no answer that was carried out, the sheet that is read again says so and nothing is sent twice;
// fails_when=the page says that the result is not known though the sheet shows it, or the group is offered again;
// no_claim=the failures are stubbed.
test("a press with no answer that went through is shown by the sheet", async () => {
  const { calls } = show(
    [
      waiting(),
      sheet({
        money: {
          rules: moneyRows(),
          proposal: proposal({ status: "approved" }),
        },
      }),
    ],
    { [APPROVE]: noAnswer },
  );
  await ready();
  await press(CONFIRM);
  await waitFor(() => expect(buttons()).not.toContain(CONFIRM));
  expect(screen.queryByRole("alert")).toBeNull();
  expect(await payloads(calls, APPROVE_PATH)).toHaveLength(1);
});

// protects=M5-1, "The rule sheet": a group somebody decided while the page was open says so, and the sheet is read again;
// fails_when=the refusal reads as a failure of the person's own, or the old press stays;
// no_claim=the answers are stubbed.
test("a group decided meanwhile says so and is read again", async () => {
  show(
    [
      waiting(),
      sheet({
        money: {
          rules: moneyRows(),
          proposal: proposal({
            status: "rejected",
            decided_by: "Omar Reyes",
            decided_at: DAY,
          }),
        },
      }),
    ],
    { [APPROVE]: () => refusal(409, "proposal_not_pending") },
  );
  await ready();
  await press(CONFIRM);
  await screen.findByText(
    "Somebody confirmed or dismissed this group meanwhile.",
  );
  // What it held stays in view, and each rule can be recorded by itself.
  expect(money().textContent).toContain(
    "Dismissed by Omar Reyes on Dec 22, 2026.",
  );
  expect(money().textContent).toContain("A late fee of $25.00 is charged.");
  expect(buttons()).toEqual([
    "Change: Late fee",
    "Change: Grace period",
    "Read again",
  ]);
});

// protects=M5-1, "The rule sheet": a group with a rule recorded by hand since the reading says so and can be read again or dismissed, and not confirmed;
// fails_when=it is offered for one press;
// no_claim=the sheet is stubbed.
test("a group with a rule recorded since is dismissed or read again", async () => {
  show(
    sheet({
      money: {
        rules: moneyRows(),
        proposal: proposal({ may_confirm: false, why_not: "rule_recorded" }),
      },
    }),
  );
  await ready();
  expect(money().textContent).toContain(
    "A rule here was recorded after the documents were read.",
  );
  expect(buttons().slice(-2)).toEqual(["Read again", DISMISS]);
});

// protects=M5-1, "The rule sheet": a new reading is asked for first, and only once it is stored are the proposals that waited dismissed, one call each; a refused request dismisses none;
// fails_when=a proposal is dismissed for a reading that was never stored, one that waited is left out, or one that could not be dismissed is not said;
// no_claim=the answers are stubbed; the server's order is its own tests'.
test("a new reading dismisses what waited, and only after it is stored", async () => {
  const before = waiting({
    documents_changed: true,
    earlier_proposals: [{ id: EARLIER_ID, group: "upkeep", read_at: DAY }],
  });
  let asked = 0;
  const { calls } = show(before, {
    [ASK]: () => {
      asked += 1;
      return asked === 1
        ? refusal(409, "already_asked")
        : executed({ request_id: REQUEST_ID });
    },
    [REJECT]: () => refusal(500, "internal_error"),
  });
  await ready();
  expect(document.body.textContent).toContain(
    "Who looks after what. This was read before Dec 22, 2026",
  );
  await press("Read again");
  await screen.findByText("The documents are being read already.");
  expect(await payloads(calls, REJECT_PATH)).toEqual([]);
  await press("Read again");
  await screen.findByText(/Some of what was read before still waits/);
  expect(await payloads(calls, ASK_PATH)).toEqual([
    { association_id: ASSOCIATION_ID },
    { association_id: ASSOCIATION_ID },
  ]);
  expect(
    (await payloads(calls, REJECT_PATH)).map((one) => one.proposal_id),
  ).toEqual([PROPOSAL_ID, EARLIER_ID]);
});

// protects=M5-1, "The rule sheet": a confirmed rule says who confirmed it and when, a typed one who recorded it, with the earlier values under History; one whose section was replaced says so; one that was settled says by whom and keeps every sentence;
// fails_when=a person's value reads as confirmed, a replaced section is not said, or a sentence of a settled contradiction is gone;
// no_claim=the sheet is stubbed.
test("a recorded rule says by whom, its earlier values and what became of its section", async () => {
  show(
    sheet({
      money: {
        rules: [
          row("late_fee", {
            standing: recorded({
              value: value("cents", 2500),
              source: { ...LATE_FEE, replaced: true },
              from_reading: true,
            }),
            history: [
              recorded({
                id: "01960000-0000-7000-8000-0000000000e2",
                value: value("cents", 0),
                by: "Omar Reyes",
              }),
            ],
          }),
        ],
      },
      fines_and_approvals: {
        rules: [
          {
            ...FINES,
            place: "group",
            standing: recorded({ value: value("cents", 5000) }),
            settled: { by: "Dana Whitcombe", at: DAY },
          },
        ],
      },
    }),
  );
  await ready();
  const text = money().textContent ?? "";
  expect(text).toContain("Confirmed by Dana Whitcombe on Dec 22, 2026.");
  expect(text).toContain("The section it rests on was replaced");
  expect(money().querySelector("details")?.textContent).toBe(
    "HistoryNo late fee. Recorded by Omar Reyes on Dec 22, 2026.",
  );
  const settled =
    screen.getByRole("region", { name: "Fines and approvals" }).textContent ??
    "";
  expect(settled).toContain("Settled by Dana Whitcombe on Dec 22, 2026");
  expect(settled).toContain("The first fine is $50.00.");
  expect(settled).toContain("A first violation is fined $25.00.");
  expect(screen.queryByText("What needs a person")).toBeNull();
});

// protects=M5-1, "What the product has": the number of homes, the state and the first month stand beside what the product has in the spec's words, one that differs under what needs a person, and no line offers a press;
// fails_when=a line is worded otherwise, or a figure that differs is not among what needs a person;
// no_claim=the sheet is stubbed.
test("what the product has stands beside what was read", async () => {
  const of = (
    fact: "unit_count" | "state" | "fiscal_year_start_month",
    read: number | string,
    has: number | string,
    section: string,
  ) => {
    const side = (one: number | string) => ({
      number: typeof one === "number" ? one : null,
      choice: typeof one === "string" ? one : null,
    });
    return {
      fact,
      read: side(read),
      recorded: side(has),
      source: { ...LATE_FEE, section_number: section },
    };
  };
  show(
    sheet(
      {},
      {
        product: [
          of("unit_count", 84, 82, "1"),
          of("unit_count", 84, 0, "2"),
          of("state", "OH", "TX", "3"),
          of("fiscal_year_start_month", 7, 1, "4"),
          of("unit_count", 82, 82, "5"),
        ],
      },
    ),
  );
  await ready();
  // Each stands on its sentence, one press from its section.
  for (const li of person().querySelectorAll("li")) {
    expect(li.querySelector("blockquote")?.textContent).toBe(
      LATE_FEE.quotation,
    );
    expect(li.querySelector("a")?.getAttribute("href")).toContain(
      `/documents/${DECLARATION_ID}`,
    );
  }
  expect(
    screen
      .getByRole("region", { name: "What the product has" })
      .querySelectorAll("blockquote"),
  ).toHaveLength(1);
  expect(
    Array.from(person().querySelectorAll(".rule-sheet-line")).map(
      (one) => one.textContent,
    ),
  ).toEqual([
    "The declaration says 84 homes. 82 are recorded here.",
    "The declaration says 84 homes. No homes are recorded yet.",
    "The declaration says Ohio. Texas is recorded here. This cannot be changed in the product.",
    "The declaration says the fiscal year begins in July. January is recorded here. This cannot be changed in the product.",
  ]);
  expect(
    screen.getByRole("region", { name: "What the product has" }).textContent,
  ).toContain("The declaration says 82 homes. 82 are recorded here.");
  expect(buttons()).toEqual([]);
});

// protects=the page's own states: a sheet that cannot be loaded can be asked for again, and an association that is not there is said to be none;
// fails_when=a failure reads as an empty sheet;
// no_claim=the answers are stubbed.
test("a sheet that did not load can be asked for again", async () => {
  show([() => new Response(null, { status: 500 }), EMPTY]);
  await userEvent.click(
    await screen.findByRole("button", { name: "Try again" }),
  );
  await ready();
  expect(money().textContent).toContain("Nothing is recorded.");
});

const LATE_FIRST = "Keep or cancel your change to Late fee first.";
const confirmButton = () =>
  screen.getByRole<HTMLButtonElement>("button", { name: CONFIRM });

// protects=M5-1, "The rule sheet": a value a person typed is never passed over by the group's press: while a rule of the group has a form that is open, or a change that was typed and not kept, the press waits and says for which rule;
// fails_when=the group can be confirmed as the agent proposed it while a person's own value stands in a form, or behind another rule's form;
// no_claim=the answers are stubbed.
test("a group waits for a change that was typed and not kept", async () => {
  const { calls } = show(waiting(), { [APPROVE]: () => executed({}) });
  await ready();
  await changeLateFee("30.00");
  expect(confirmButton().disabled).toBe(true);
  expect(money().textContent).toContain(LATE_FIRST);
  // Another rule's form takes the place of this one, and the typing stays.
  await press("Change: Grace period");
  expect(money().textContent).toContain(LATE_FIRST);
  await userEvent.click(
    within(screen.getByRole("form", { name: "Grace period" })).getByRole(
      "button",
      { name: "Cancel" },
    ),
  );
  expect(confirmButton().disabled).toBe(true);
  fireEvent.click(confirmButton());
  await press("Change: Late fee");
  const form = screen.getByRole("form", { name: "Late fee" });
  expect(within(form).getByLabelText<HTMLInputElement>("Value").value).toBe(
    "30.00",
  );
  expect(await payloads(calls, APPROVE_PATH)).toEqual([]);
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  expect(money().textContent).not.toContain(LATE_FIRST);
  await press(CONFIRM);
  await waitFor(async () =>
    expect(await payloads(calls, APPROVE_PATH)).toHaveLength(1),
  );
});

async function keepLateFee(to: string) {
  const form = await changeLateFee(to);
  await userEvent.click(
    within(form).getByRole("button", { name: "Keep this change" }),
  );
}
const LOST = "You changed this to $30.00. It is not recorded.";
const HELD = "It is recorded when you confirm the group.";

// protects=M5-1, "The rule sheet": a change that was kept is shown as waiting for the group's press only while there is one: once the group was dismissed, or somebody else confirmed it, the row shows the value that stands, says that the change is not recorded and keeps it in the form; recorded by its own press it is let go;
// fails_when=the row shows the person's value as its own, says that a press will record it where none can, loses what was typed, or still holds it after it was recorded;
// no_claim=the sheets are stubbed.
test("a kept change whose group is decided is not recorded, and says so", async () => {
  const rejected = sheet({
    money: {
      rules: moneyRows(),
      proposal: proposal({ status: "rejected", decided_by: "Dana Whitcombe" }),
    },
  });
  const [late] = moneyRows();
  const confirmed = (cents: number) =>
    sheet({
      money: {
        rules: [
          {
            ...late,
            standing: recorded({
              id: `01960000-0000-7000-8000-0000000000${cents === 2500 ? "e3" : "e4"}`,
              value: value("cents", cents),
              by: "Omar Reyes",
              from_reading: cents === 2500,
            }),
          } as SheetRow,
        ],
        proposal: proposal({ status: "approved" }),
      },
    });
  for (const [after, name] of [
    [rejected, DISMISS],
    [confirmed(2500), CONFIRM],
  ] as const) {
    cleanup();
    queryClient.clear();
    const { calls } = show([waiting(), after, confirmed(3000)], {
      [REJECT]: () => executed({}),
      // Somebody else confirmed it first, so the person's call is refused.
      [RECORD]: () => {
        const own = calls.filter((one) => one.url.endsWith(RECORD_PATH));
        return name === CONFIRM && own.length === 1
          ? refusal(409, "changed_meanwhile", "changed_meanwhile: late_fee")
          : executed({ rule_ids: [] });
      },
    });
    await ready();
    await keepLateFee("30.00");
    expect(money().textContent).toContain(HELD);
    await press(name);
    await waitFor(() => expect(money().textContent).toContain(LOST));
    expect(money().textContent).not.toContain(HELD);
    expect(money().querySelector(".rule-sheet-value")?.textContent).toBe(
      "$25.00",
    );
    await press("Change: Late fee");
    const form = screen.getByRole("form", { name: "Late fee" });
    expect(within(form).getByLabelText<HTMLInputElement>("Value").value).toBe(
      "30.00",
    );
    await userEvent.click(
      within(form).getByRole("button", { name: "Record it" }),
    );
    await waitFor(() =>
      expect(money().querySelector(".rule-sheet-value")?.textContent).toBe(
        "$30.00",
      ),
    );
    expect(money().textContent).not.toContain(LOST);
    expect(money().textContent).not.toContain(HELD);
  }
});

const STAND_IN_WILL =
  "A stand-in reads them. It knows only the made-up documents' wording, and calls no model.";
const STAND_IN_DID =
  "Read by a stand-in that knows only the made-up documents' wording. No model was called.";

// protects=the page says who reads: before the press that asks who will, and beside a reading who did, each from what the server sends, so that the words of the stand-in stand for it alone;
// fails_when=nothing is said, a model's reading is called the stand-in's or the other way round, or a reading that failed or was never made is said to have been made;
// no_claim=who read is the server's to say.
test("the page says who read the documents and who will", async () => {
  const table: [Partial<Sheet>, string[]][] = [
    [{ state: "not_asked", read_by: null }, [STAND_IN_WILL]],
    [{}, [STAND_IN_DID]],
    [
      { state: "not_asked", read_by: null, reader: "model" },
      ["A model reads them."],
    ],
    [{ reader: "model", read_by: "model" }, ["Read by a model."]],
    // Read before by the stand-in, and a model would read them now.
    [{ reader: "model" }, [STAND_IN_DID, "A model reads them."]],
    [{ state: "not_read" }, [STAND_IN_WILL]],
    [{ state: "too_large", read_by: null }, []],
    [{ state: "no_documents", read_by: null }, []],
  ];
  for (const [of, words] of table) {
    cleanup();
    queryClient.clear();
    show(sheet({}, of));
    const page = await ready();
    const [, ...notes] = Array.from(
      page.querySelectorAll(":scope > .rule-sheet-note"),
    ).map((one) => one.textContent);
    expect(notes, JSON.stringify(of)).toEqual(words);
  }
});

// protects=M5-1, "The rule sheet": a press that was carried out, or refused, after which the sheet could not be read again says what it came to and that the sheet in view is the old one, and nothing more is sent until it was read;
// fails_when=the old sheet stays with its presses and no word;
// no_claim=the failures are stubbed.
test("a press whose sheet cannot be read again says what it came to", async () => {
  const down = () => new Response(null, { status: 500 });
  const after = sheet({
    money: { rules: moneyRows(), proposal: proposal({ status: "approved" }) },
  });
  for (const [answer, words] of [
    [
      () => executed({}),
      "This was carried out, and the sheet could not be read again.",
    ],
    [
      () => refusal(409, "proposal_not_pending"),
      "Nothing was recorded, and the sheet could not be read again.",
    ],
  ] as const) {
    cleanup();
    queryClient.clear();
    const { calls } = show([waiting(), down, down, after], {
      [APPROVE]: answer,
    });
    await ready();
    await press(CONFIRM);
    expect((await screen.findByRole("alert")).textContent).toContain(words);
    await waitFor(() =>
      expect(
        screen.getByRole<HTMLButtonElement>("button", { name: "Look again" })
          .disabled,
      ).toBe(false),
    );
    expect(confirmButton().disabled).toBe(true);
    // Still not read: the words stay.
    await press("Look again");
    await waitFor(() =>
      expect(
        screen.getByRole<HTMLButtonElement>("button", { name: "Look again" })
          .disabled,
      ).toBe(false),
    );
    expect(screen.getByRole("alert").textContent).toContain(words);
    await press("Look again");
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
    expect(buttons()).not.toContain(CONFIRM);
    expect(await payloads(calls, APPROVE_PATH)).toHaveLength(1);
  }
});

// protects=criterion 18: once a document was added an answer of the old reading is no longer offered as the one that stands, and a value typed then names no reading;
// fails_when=**This one stands** is offered on an old reading, or a typed value is given to it;
// no_claim=the sheet is stubbed.
test("an old reading's answer is not offered, and a typed value names no reading", async () => {
  const { calls } = show(
    sheet(
      { fines_and_approvals: { rules: [FINES] } },
      { documents_changed: true },
    ),
  );
  await ready();
  expect(buttons()).toEqual(["Read again", "Record a value: First fine"]);
  await press("Record a value: First fine");
  const form = screen.getByRole("form", { name: "First fine" });
  await userEvent.type(within(form).getByLabelText("Value"), "50.00");
  await userEvent.selectOptions(
    within(form).getByLabelText("The section it rests on"),
    within(form).getByRole("option", { name: /^Rules 8/ }),
  );
  await userEvent.click(
    within(form).getByRole("button", { name: "Record it" }),
  );
  await waitFor(async () =>
    expect(await payloads(calls, RECORD_PATH)).toMatchObject([
      {
        rules: [{ value: value("cents", 5000), sheet_request_id: null }],
      },
    ]),
  );
});

// protects=a rule that is not certain because its own sentence was read two ways says so of that sentence, which stands once: it is never called another sentence;
// fails_when=the sentence is shown twice, is called another one, or the doubt is not said; or a sentence that is another one is no longer shown;
// no_claim=which sentences are in doubt is the server's.
test("a sentence that was read two ways is shown once and said to be in doubt", async () => {
  const other = source("Fines may vary.", { section_number: "8.2" });
  const DOUBT =
    "This same sentence was also read another way, which could not be checked.";
  const ANOTHER =
    "Another sentence may speak of this and could not be checked.";
  for (const [open, another] of [
    [[OTHER_FINE], false],
    [[OTHER_FINE, OTHER_FINE, other], true],
  ] as const) {
    cleanup();
    queryClient.clear();
    show(
      sheet({
        fines_and_approvals: {
          rules: [
            row("fine_later_cents", {
              place: "person",
              state: "not_certain",
              answers: [{ value: value("cents", 7500), sources: [OTHER_FINE] }],
              open: [...open],
            }),
          ],
        },
      }),
    );
    await ready();
    const text = person().textContent ?? "";
    expect(text.split(OTHER_FINE.quotation)).toHaveLength(2);
    expect(text).toContain(DOUBT);
    expect(text.includes(ANOTHER)).toBe(another);
    expect(text.includes("Fines may vary.")).toBe(another);
    expect(buttons()).toContain("This one stands: $75.00");
  }
});

// protects=a group with no **Confirm** always says why: where the page itself finds that what would be recorded is not what stands there, and the server gives no reason, one sentence says so;
// fails_when=**Dismiss** stands alone with no word, or the sentence stands beside the server's own reason or beside a **Confirm**;
// no_claim=that the server never sends such a sheet is its own to hold.
test("a group that cannot be confirmed for no given reason says so", async () => {
  const words = "This group cannot be confirmed:";
  const [late, grace] = moneyRows();
  const otherSentence = {
    ...late,
    answers: [{ value: value("cents", 2500), sources: [GRACE, LATE_FEE] }],
  } as SheetRow;
  for (const [rules, given, says] of [
    [[otherSentence, grace as SheetRow], proposal(), true],
    [
      moneyRows(),
      proposal({ may_confirm: false, why_not: "rule_recorded" }),
      false,
    ],
    [moneyRows(), proposal(), false],
  ] as const) {
    cleanup();
    queryClient.clear();
    show(sheet({ money: { rules: [...rules], proposal: given } }));
    await ready();
    expect(money().textContent?.includes(words)).toBe(says);
    expect(buttons().includes(CONFIRM)).toBe(given.may_confirm && !says);
  }
});

// protects=**This one stands** on one rule leaves another rule's open form as it is, with what was typed; and a form that was closed by opening another says on its row that the typing is kept;
// fails_when=the press closes the form or drops the value, or typed text is held with no word;
// no_claim=the answers are stubbed.
test("a press on one rule leaves what is typed for another", async () => {
  const other = row("fine_second_cents", {
    place: "person",
    state: "nothing_found",
  });
  const settled = row("fine_first_cents", {
    standing: recorded({ value: value("cents", 5000) }),
  });
  show([
    sheet({ fines_and_approvals: { rules: [FINES, other] } }),
    sheet({ fines_and_approvals: { rules: [settled, other] } }),
  ]);
  await ready();
  await press("Record a value: Second fine");
  const form = () => screen.getByRole("form", { name: "Second fine" });
  await userEvent.type(within(form()).getByLabelText("Value"), "70.00");
  await press("This one stands: $50.00");
  await waitFor(() =>
    expect(buttons()).not.toContain("This one stands: $50.00"),
  );
  expect(within(form()).getByLabelText<HTMLInputElement>("Value").value).toBe(
    "70.00",
  );

  await press("Change: First fine");
  const kept = "What you typed here is kept, and is not recorded.";
  expect(person().textContent).toContain(kept);
  await press("Record a value: Second fine");
  expect(within(form()).getByLabelText<HTMLInputElement>("Value").value).toBe(
    "70.00",
  );
  expect(person().textContent).not.toContain(kept);
});

// protects=on a copy where nothing reads documents the page says so and offers no press that would wait for nothing, in every state that has such a press elsewhere;
// fails_when=a button asks for a reading there, the words are missing, or a request that nothing will answer is said to be being read;
// no_claim=whether anything reads is the server's to say.
test("where nothing reads documents no press asks for a reading", async () => {
  const words = "Nothing reads documents on this copy yet.";
  const asks = /^(Read the documents|Read again|Ask again)/;
  for (const of of [
    { state: "not_asked", read_by: null },
    { state: "asked", read_by: null },
    { state: "overdue", read_by: null },
    { state: "not_read" },
    { state: "documents_changed", read_by: null },
    { state: "level_changed", read_by: null },
    { documents_changed: true },
  ] as Partial<Sheet>[]) {
    for (const reader of ["none", "stand_in"] as const) {
      cleanup();
      queryClient.clear();
      show(
        sheet(
          {
            money: {
              rules: moneyRows(),
              proposal: proposal({
                may_confirm: false,
                why_not: "rule_recorded",
              }),
            },
          },
          { ...of, reader },
        ),
      );
      const page = await ready();
      const of_what = `${JSON.stringify(of)} ${reader}`;
      expect(
        buttons().some((one) => asks.test(one ?? "")),
        of_what,
      ).toBe(reader !== "none");
      expect(page.textContent?.includes(words), of_what).toBe(
        reader === "none",
      );
      if (reader === "none") {
        expect(page.textContent).not.toContain("are being read");
      }
    }
  }
});

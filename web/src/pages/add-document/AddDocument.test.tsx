// The form that adds a document, on the documents page
// (docs/specs/m5-1-association-onboarding.md, "The two forms"). Every name
// and text here is made up.
import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import { queryClient, type StaffUser } from "../../api/client";
import type { Amends, Split, SplitSection } from "../../api/onboarding";
import { SESSION_KEY } from "../../session";
import { ADMIN, json, renderAt, stubFetch } from "../../test/helpers";
import { Documents } from "../Documents";
import {
  executed,
  noAnswer,
  ROLES,
  refusal,
  staff,
} from "../owner-emails/support";
import { change, heldOf, letAllGo } from "./drafts";

const UNDER = "/api/associations/01960000-0000-7000-8000-0000000000a1";
const PAGE = "/associations/01960000-0000-7000-8000-0000000000a1/documents";
const SPLIT_PATH = `${UNDER}/document-sections`;
const LOOK_PATH = `${UNDER}/amendment-sections`;
const SAVE_PATH = "/api/commands/record_document";
const RULES_ID = "01960000-0000-7000-8000-0000000000d1";
const NEW_ID = "01960000-0000-7000-8000-0000000000d9";
const MARKUP = "<img src=x onerror=alert(1)>";

const RULES = {
  id: RULES_ID,
  kind: "rules",
  title: "Rules of Abbott",
  effective_date: "2021-01-01",
  amends_document_id: null,
  amended_by: [],
  section_count: 2,
  recorded_at: "2026-11-26T10:00:00.000000Z",
};

function section(
  number: string,
  heading: string,
  given: Partial<SplitSection> = {},
): SplitSection {
  return {
    number,
    heading,
    body: `The text of ${heading}.`,
    line: 1,
    missing: [],
    article: null,
    numbers_in_text: [],
    titles_in_text: [],
    amends: null,
    ...given,
  };
}

function split(sections: SplitSection[], given: Partial<Split> = {}): Split {
  return {
    sections: sections.map((one, at) => ({ ...one, line: 2 * at + 1 })),
    outside: [],
    question: null,
    ...given,
  };
}

type Stubs = Parameters<typeof stubFetch>[0];

function server(routes: Stubs = {}, entry = true, items: unknown[] = [RULES]) {
  return stubFetch({
    [`GET ${UNDER}/documents`]: () => json(200, { items, next_cursor: null }),
    [`GET ${UNDER}/document-entry`]: () => json(200, { open: entry }),
    [`GET /api/documents/${RULES_ID}`]: () => json(404, {}),
    [`GET /api/documents/${NEW_ID}`]: () => json(404, {}),
    ...routes,
  });
}

function Address() {
  const { pathname, search } = useLocation();
  return <p data-testid="address">{`${pathname}${search}`}</p>;
}

function show(user: StaffUser | null = ADMIN, path = PAGE) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <>
      <Routes>
        <Route
          path="/associations/:associationId/documents"
          element={<Documents />}
        />
        <Route
          path="/associations/:associationId/documents/:documentId"
          element={<Documents />}
        />
      </Routes>
      <Address />
    </>,
  );
}

const TEXT = `1 Pets\n${MARKUP}\n2 Trash\nPut it out.`;

/** Fills in the first step and asks for the sections. */
async function fillIn(kind = "rules", text = TEXT) {
  await userEvent.click(
    await screen.findByRole("button", { name: "Add a document" }),
  );
  fireEvent.change(screen.getByLabelText("Kind"), { target: { value: kind } });
  fireEvent.change(screen.getByLabelText("Title"), {
    target: { value: "House Rules" },
  });
  fireEvent.change(screen.getByLabelText("Date it takes effect"), {
    target: { value: "2026-01-01" },
  });
  if (kind === "amendment") {
    fireEvent.change(screen.getByLabelText("The document it amends"), {
      target: { value: RULES_ID },
    });
  }
  fireEvent.change(screen.getByLabelText("Text"), { target: { value: text } });
  await userEvent.click(
    screen.getByRole("button", { name: "Show the sections" }),
  );
}

function form(): HTMLElement {
  return document.querySelector(".add-document") as HTMLElement;
}
function save(): HTMLButtonElement {
  return screen.getByRole("button", { name: "Save the document" });
}
async function sentTo(calls: Request[], path: string): Promise<unknown[]> {
  return Promise.all(
    calls
      .filter((one) => new URL(one.url).pathname === path)
      .map((one) => one.clone().json()),
  );
}

beforeEach(() => {
  queryClient.clear();
  letAllGo();
});
afterEach(() => vi.unstubAllGlobals());

// protects=who is offered the form, and what a copy that takes no document says to everyone;
// fails_when=a reader or an accountant is offered it, or a hosted copy offers it or says nothing;
// no_claim=the server refuses by itself.
test("the form is offered to an admin and a manager, where this copy takes documents", async () => {
  for (const role of ROLES) {
    queryClient.clear();
    server();
    const page = show(staff(role));
    await waitFor(() =>
      expect(
        queryClient.getQueryData(["document-entry", UNDER.slice(18)]),
      ).toEqual({
        open: true,
      }),
    );
    expect(
      screen.queryByRole("button", { name: "Add a document" }) !== null,
      role,
    ).toBe(role === "admin" || role === "manager");
    page.unmount();

    queryClient.clear();
    server({}, false);
    const hosted = show(staff(role), `${PAGE}?add=document`);
    expect(
      await screen.findByText("Documents cannot be added on this copy."),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Add a document" })).toBeNull();
    expect(form()).toBeNull();
    hosted.unmount();
  }
});

// protects=criteria 3 and 21: the sections are shown before anything is saved, a text as text, and one press saves the whole once;
// fails_when=markup is drawn, two presses send two calls, or the payload is not what was shown;
// no_claim=requests are stubbed.
test("the sections are shown as text and saved whole by one press", async () => {
  let answer: (response: Response) => void = () => {};
  const { calls } = server({
    [`POST ${SPLIT_PATH}`]: () =>
      json(
        200,
        split([
          section("1", "Pets", { body: MARKUP }),
          section("2", "Trash", { body: "Put it out." }),
        ]),
      ),
    [`POST ${SAVE_PATH}`]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  show();
  await fillIn();
  expect(await screen.findByText(MARKUP)).toBeTruthy();
  expect(document.querySelector("img")).toBeNull();
  expect(form().textContent).toContain(
    "A document cannot be changed or deleted once it is saved.",
  );
  expect(await sentTo(calls, SAVE_PATH)).toHaveLength(0);

  // Two presses before the page is drawn again.
  const button = save();
  fireEvent.click(button);
  fireEvent.click(button);
  await waitFor(async () =>
    expect(await sentTo(calls, SAVE_PATH)).toHaveLength(1),
  );
  expect(await sentTo(calls, SAVE_PATH)).toMatchObject([
    {
      payload: {
        association_id: UNDER.slice(18),
        kind: "rules",
        title: "House Rules",
        effective_date: "2026-01-01",
        amends_document_id: null,
        sections: [
          { number: "1", heading: "Pets", body: MARKUP },
          { number: "2", heading: "Trash", body: "Put it out." },
        ],
      },
    },
  ]);
  answer(executed({ document_id: NEW_ID, section_count: 2 }));
  await waitFor(() =>
    expect(screen.getByTestId("address").textContent).toBe(`${PAGE}/${NEW_ID}`),
  );
  expect(form()).toBeNull();
});

// protects=criterion 3: each state of the form's table in its words, and saving waits;
// fails_when=a sentence differs from the spec's or a document that needs a person can be saved;
// no_claim=the limits' own arithmetic is draft.test.ts's.
test("the page says what keeps a document from being saved", async () => {
  server({
    [`POST ${SPLIT_PATH}`]: () =>
      json(
        200,
        split(
          [
            section("1", "Pets", {
              body: "Two.",
              numbers_in_text: ["1", "2", "3"].map((number) => ({
                number,
                line: 2,
              })),
            }),
            section("4", "Trash", {
              missing: ["2", "3"],
              article: { name: "V", number: "1" },
            }),
          ],
          {
            outside: [
              {
                line: 9,
                text: "ARTICLE IX",
                reason: "article",
                before_section: 2,
              },
            ],
          },
        ),
      ),
  });
  show();
  await fillIn();
  const said = () => form().textContent ?? "";
  await waitFor(() => expect(said()).toContain("ARTICLE IX"));
  for (const words of [
    "10 characters are in no section and will not be saved",
    "Section 2 is missing before this one.",
    "Section 3 is missing before this one.",
    "Lines in this section begin with a number: 1, 2, 3. Split it there if one is a section.",
    "This document numbers its sections again under each article. Section 1 of Article V is saved as 4.",
  ]) {
    expect(said()).toContain(words);
  }
  expect(save().disabled).toBe(false);

  const [number] = screen.getAllByLabelText("Number");
  const [heading] = screen.getAllByLabelText("Heading");
  const given = (field: HTMLElement | undefined, value: string) =>
    fireEvent.change(field as HTMLElement, { target: { value } });
  given(number, "4");
  expect(said()).toContain("Section 4 stands twice.");
  expect(save().disabled).toBe(true);
  given(number, "4.2(a)");
  expect(said()).toContain("Use letters, digits and dots.");
  expect(save().disabled).toBe(true);
  given(number, "1");
  given(heading, "");
  expect(said()).toContain("Section 1 has no heading.");
  expect(save().disabled).toBe(true);
  given(heading, "Pets");
  expect(save().disabled).toBe(false);

  // A split at the first line leaves the section above with no text.
  await userEvent.click(
    screen.getAllByRole("button", {
      name: "Split this section",
    })[0] as HTMLElement,
  );
  given(screen.getByLabelText("Its number"), "2");
  given(screen.getByLabelText("Its heading"), "Cats");
  await userEvent.click(screen.getByRole("button", { name: "Split it here" }));
  expect(said()).toContain("Section 1 has no text.");
  expect(said()).not.toContain("Section 2 is missing before this one.");
  expect(save().disabled).toBe(true);

  // Text in no section can be made one.
  await userEvent.click(screen.getByRole("button", { name: "Make a section" }));
  given(screen.getByLabelText("Its number"), "9");
  given(screen.getByLabelText("Its heading"), "Nine");
  await userEvent.click(
    screen.getByRole("button", { name: "Make it a section" }),
  );
  expect(said()).not.toContain("are in no section");
  expect(screen.getAllByLabelText("Number")).toHaveLength(4);
});

// protects=the two questions of the splitter in their words, each answer sent with the ones before, and saving waits;
// fails_when=a question is worded otherwise, an earlier answer is dropped, or a document can be saved while one stands;
// no_claim=what the server makes of an answer is its own test.
test("a question waits for its answer, and every answer is sent each time", async () => {
  const answers = [
    split([section("3", "No trucks")], {
      question: { kind: "contents", until_line: 14 },
    }),
    split([section("3", "No trucks")], {
      question: {
        kind: "twice",
        number: "3",
        first_line: 9,
        first_heading: "No trucks",
        later_line: 20,
        later_heading: "Trash",
      },
    }),
    split([section("3", "Trash")]),
  ];
  const { calls } = server({
    [`POST ${SPLIT_PATH}`]: () => json(200, answers.shift()),
  });
  show();
  await fillIn();
  expect(
    await screen.findByText(
      "The numbers and headings begin again. Is what stands above a table of contents?",
    ),
  ).toBeTruthy();
  expect(save().disabled).toBe(true);
  await userEvent.click(screen.getByRole("button", { name: "No" }));
  expect(
    await screen.findByText(
      "Section 3 stands twice: No trucks, and Trash. Which is the section?",
    ),
  ).toBeTruthy();
  expect(save().disabled).toBe(true);
  await userEvent.click(screen.getByRole("button", { name: "Trash, line 20" }));
  await waitFor(() => expect(save().disabled).toBe(false));
  expect(await sentTo(calls, SPLIT_PATH)).toMatchObject([
    { contents: null, twice: [] },
    { contents: false, twice: [] },
    { contents: false, twice: [{ first_line: 9, line: 20 }] },
  ]);
});

const LATE = {
  number: "4.3",
  sentence: "Section 4.3 is replaced as follows: The fee is $50.00.",
};
const PETS = {
  number: "1",
  heading: "Pets",
  body: "Two pets are kept.",
  replaced_by: null,
};
const LATE_FEES = {
  number: "4.3",
  heading: "Assessments: Late Fees",
  body: `The late fee is $25.00. <b>${"It is due at once. ".repeat(30)}</b>`,
  replaced_by: "First Amendment of Abbott",
};
function amends(given: Partial<Amends>): Amends {
  return { replaces: null, names: [], ...given };
}

// protects=criterion 4: an amendment is saved only once a person ticked what each section does, and each shows the number and the sentence it goes by;
// fails_when=a section is settled by its number or its text, a box is ticked when it is drawn, a tick outlives its number, or the sentences are not the spec's;
// no_claim=what a text names is the server's to read.
test("an amendment waits until a person ticked every section", async () => {
  const { calls } = server({
    [`POST ${SPLIT_PATH}`]: () =>
      json(
        200,
        split([
          section("1", "Dogs", {
            amends: amends({ replaces: PETS }),
          }),
          section("7", "Bicycles", { amends: amends({}) }),
          section("8", "Late Fees", { amends: amends({ names: [LATE] }) }),
        ]),
      ),
    [`POST ${LOOK_PATH}`]: async (request) => {
      const { sections } = (await request.json()) as {
        sections: { number: string }[];
      };
      return json(200, {
        document: { id: RULES_ID, title: RULES.title },
        items: sections.map(({ number }) =>
          number === "4.3"
            ? amends({
                replaces: LATE_FEES,
                names: [LATE],
              })
            : amends({}),
        ),
      });
    },
    [`POST ${SAVE_PATH}`]: () => refusal(409, "amends_amendment"),
  });
  show();
  await fillIn("amendment");
  const said = () => form().textContent ?? "";
  await waitFor(() =>
    expect(said()).toContain(
      "Would replace section 1, Pets, of the Rules and regulations.",
    ),
  );
  expect(said()).toContain(
    "Replaces nothing. No section 7 stands in Rules of Abbott. Give it the number of the section it replaces, or keep it as an addition.",
  );
  expect(said()).toContain("Its text names section 4.3, and its number is 8.");
  expect(said()).toContain(
    'Its text says: "Section 4.3 is replaced as follows: The fee is $50.00."',
  );
  // Said of the two sections whose texts suggest none, and of no other.
  expect(
    screen.getAllByText(
      "No number is suggested for this text. Read it and choose.",
    ),
  ).toHaveLength(2);
  // Every box waits for a person, and nothing ticks more than one.
  expect(
    screen.getAllByRole<HTMLInputElement>("checkbox").map((one) => one.checked),
  ).toEqual([false, false, false]);
  expect(save().disabled).toBe(true);

  await userEvent.click(
    screen.getByLabelText(
      "This text takes the place of the whole of section 1, Pets",
    ),
  );
  expect(said()).toContain(
    "Replaces section 1, Pets, of the Rules and regulations.",
  );
  expect(said()).not.toContain("Would replace");
  const [bicycles] = screen.getAllByLabelText("It is an addition");
  await userEvent.click(bicycles as HTMLElement);
  expect(save().disabled).toBe(true);
  await userEvent.click(screen.getByRole("button", { name: "Use 4.3" }));
  await waitFor(() =>
    expect(said()).toContain(
      "Would replace section 4.3, Assessments: Late Fees, of the Rules and regulations.",
    ),
  );
  // Its text names that very section, and a person still ticks it.
  const late = screen.getByLabelText<HTMLInputElement>(
    "This text takes the place of the whole of section 4.3, Assessments: Late Fees",
  );
  expect(late.checked).toBe(false);
  expect(save().disabled).toBe(true);
  await userEvent.click(late);
  expect(said()).not.toContain("Would replace");
  await waitFor(() => expect(save().disabled).toBe(false));

  // Another number takes the tick back.
  fireEvent.change(screen.getAllByLabelText("Number")[1] as HTMLElement, {
    target: { value: "6" },
  });
  await waitFor(() => expect(said()).toContain("No section 6 stands in"));
  expect(
    (screen.getByLabelText("It is an addition") as HTMLInputElement).checked,
  ).toBe(false);
  expect(save().disabled).toBe(true);
  expect(await sentTo(calls, SAVE_PATH)).toHaveLength(0);
});

// protects=criterion 4: a sentence that is the whole of a section's text stands once, as the text, and one that is a part of it is quoted at the box as well;
// fails_when=the same words stand twice, or a sentence that is not all of the text is left out;
// no_claim=which sentence names a section is the server's to read.
test("a sentence that is the whole text is not said twice", async () => {
  const names = [LATE];
  const whole = section("8", "Late Fees", { amends: amends({ names }) });
  const part = section("9", "Fees", { amends: amends({ names }) });
  server({
    [`POST ${SPLIT_PATH}`]: () =>
      json(
        200,
        split([
          { ...whole, body: LATE.sentence.replace(": ", ":\n") },
          { ...part, body: `${LATE.sentence} It is due at once.` },
        ]),
      ),
  });
  show();
  await fillIn("amendment");
  await screen.findAllByRole("button", { name: "Use 4.3" });
  const [one, other] = Array.from(form().querySelectorAll("fieldset")).map(
    (each) => each.textContent ?? "",
  );
  expect(one).not.toContain("Its text says");
  expect(one).not.toContain("No number is suggested");
  expect(one).toContain("Section 4.3 is replaced as follows:");
  expect(other).toContain(`Its text says: "${LATE.sentence}"`);
});

// protects=criterion 4: a change of a part suggests its section and ticks nothing, what a tick does and the old section's text stand at the box, and the way the page names records the section under a number the document does not have;
// fails_when=the suggestion is ticked or missing, the old text is missing, is set as HTML or stands open where it is long, or what is sent has the old section's number;
// no_claim=requests are stubbed: that such a section leaves the old one in force is `test_document_entry.py`'s.
test("a change of a part is recorded and replaces nothing", async () => {
  const part = {
    number: "4.3",
    sentence: "Section 4.3(b) is replaced: The fee is $50.00.",
  };
  const { calls } = server({
    [`POST ${SPLIT_PATH}`]: () =>
      json(
        200,
        split([
          section("4.3", "Late Fees", {
            amends: amends({ replaces: LATE_FEES, names: [part] }),
          }),
        ]),
      ),
    [`POST ${LOOK_PATH}`]: () =>
      json(200, {
        document: { id: RULES_ID, title: RULES.title },
        items: [amends({ names: [part] })],
      }),
    [`POST ${SAVE_PATH}`]: () => noAnswer(),
  });
  show();
  await fillIn("amendment");
  const whole = await screen.findByLabelText<HTMLInputElement>(
    "This text takes the place of the whole of section 4.3, Assessments: Late Fees",
  );
  expect(whole.checked).toBe(false);
  expect(save().disabled).toBe(true);
  const said = form().textContent ?? "";
  expect(said).toContain(`Its text says: "${part.sentence}"`);
  expect(said).toContain(
    "If a text changes only a part of a section, do not tick that it takes that section's place. Give it a number that the document does not have, such as 4.3.b, and keep it as an addition: the section you have now stays in force.",
  );
  expect(said).toContain("Section 4.3 in Rules of Abbott:");
  expect(said).toContain(
    "First Amendment of Abbott has replaced this section already.",
  );
  const old = screen.getByText(/^The late fee is \$25\.00\./);
  expect(old.textContent).toBe(LATE_FEES.body);
  expect(old.querySelector("b")).toBeNull();
  expect(old.className).toContain("add-document-closed");
  await userEvent.click(
    screen.getByRole("button", { name: "Show the whole section" }),
  );
  expect(old.className).not.toContain("add-document-closed");

  fireEvent.change(screen.getByLabelText("Number"), {
    target: { value: "4.3.b" },
  });
  const addition =
    await screen.findByLabelText<HTMLInputElement>("It is an addition");
  expect(addition.checked).toBe(false);
  expect(save().disabled).toBe(true);
  // The suggestion stays in view, and nobody has to take it.
  expect(screen.getByRole("button", { name: "Use 4.3" })).toBeTruthy();
  await userEvent.click(addition);
  await userEvent.click(save());
  await waitFor(async () =>
    expect(await sentTo(calls, SAVE_PATH)).toHaveLength(1),
  );
  expect(await sentTo(calls, SAVE_PATH)).toMatchObject([
    { payload: { sections: [{ number: "4.3.b", heading: "Late Fees" }] } },
  ]);
});

// protects=what was pasted is kept through every refusal and failure, and each refusal has its words;
// fails_when=a refusal empties the form, a failed press sent again takes another key, or a code has the common sentence;
// no_claim=requests are stubbed.
test("a refusal or a failure keeps what was typed", async () => {
  const replies = [
    () => noAnswer(),
    () => refusal(500, "internal_error"),
    () => refusal(409, "title_taken"),
    () => refusal(403, "document_entry_off"),
  ];
  const { calls } = server({
    [`POST ${SPLIT_PATH}`]: () => json(200, split([section("1", "Pets")])),
    [`POST ${SAVE_PATH}`]: () => (replies.shift() ?? (() => json(500, {})))(),
  });
  show();
  await fillIn();
  await screen.findByLabelText("Number");
  fireEvent.change(screen.getByLabelText("Heading"), {
    target: { value: "All pets" },
  });
  await userEvent.click(save());
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The result is not known. Press Save the document again: it is not saved twice. Nothing here can be changed until then.",
  );
  // Another title or another section would be another document.
  expect(
    document.querySelector<HTMLFieldSetElement>("fieldset")?.disabled,
  ).toBe(true);
  expect(
    screen.getByRole<HTMLButtonElement>("button", { name: "Back to the text" })
      .disabled,
  ).toBe(true);
  await userEvent.click(save());
  await waitFor(() =>
    expect(screen.getByRole("alert").textContent).toBe(
      "Could not save. Try again.",
    ),
  );
  const sent = (await sentTo(calls, SAVE_PATH)) as {
    idempotency_key: string;
  }[];
  expect(sent[1]?.idempotency_key).toBe(sent[0]?.idempotency_key);
  // The answer is known now, and the form can be changed again.
  expect(
    document.querySelector<HTMLFieldSetElement>("fieldset")?.disabled,
  ).toBe(false);

  await userEvent.click(save());
  expect(
    await screen.findByText(
      "This association has a document with this title already. Give this one another title.",
    ),
  ).toBeTruthy();
  expect((screen.getByLabelText("Text") as HTMLTextAreaElement).value).toBe(
    TEXT,
  );
  fireEvent.change(screen.getByLabelText("Title"), {
    target: { value: "House Rules 2026" },
  });
  await userEvent.click(
    screen.getByRole("button", { name: "Show the sections" }),
  );
  // The same text keeps what was made of it, and is not split again.
  expect((screen.getByLabelText("Heading") as HTMLInputElement).value).toBe(
    "All pets",
  );
  expect(await sentTo(calls, SPLIT_PATH)).toHaveLength(1);
  await userEvent.click(save());
  await waitFor(() =>
    expect(screen.getByRole("alert").textContent).toBe(
      "Documents cannot be added on this copy.",
    ),
  );

  // Closed and opened again it holds what it held.
  await userEvent.click(screen.getByRole("button", { name: "Close" }));
  expect(form()).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Add a document" }));
  expect((screen.getByLabelText("Heading") as HTMLInputElement).value).toBe(
    "All pets",
  );
});

// protects=a text that could not be split is kept, and a document can be added where none is;
// fails_when=a failed split empties the text, or an amendment can be begun with nothing to amend;
// no_claim=none.
test("a failed split keeps the text, and nothing can be amended where nothing is recorded", async () => {
  server({ [`POST ${SPLIT_PATH}`]: () => json(500, {}) }, true, []);
  show(ADMIN, `${PAGE}?add=document`);
  fireEvent.change(await screen.findByLabelText("Kind"), {
    target: { value: "amendment" },
  });
  expect(
    screen.getByText("No document is recorded that an amendment could amend."),
  ).toBeTruthy();
  expect(
    (
      screen.getByRole("button", {
        name: "Show the sections",
      }) as HTMLButtonElement
    ).disabled,
  ).toBe(true);
  await userEvent.click(screen.getByRole("button", { name: "Close" }));
  await fillIn();
  expect((await within(form()).findByRole("alert")).textContent).toBe(
    "The text could not be split. Try again.",
  );
  expect((screen.getByLabelText("Text") as HTMLTextAreaElement).value).toBe(
    TEXT,
  );
});

const LOSES =
  "What you changed in the sections is lost if the text is split again.";
const headingField = () => screen.getByLabelText<HTMLInputElement>("Heading");

// protects=what a person changed in the sections is not lost without their word: another text, or the questions asked again, splits only once they said so, and where nothing was changed it splits at once;
// fails_when=a split drops a heading, a number, a join or a tick unasked, or the question is put where nothing would be lost;
// no_claim=requests are stubbed.
test("a new split asks first where something was changed by hand", async () => {
  const { calls } = server({
    [`POST ${SPLIT_PATH}`]: () => json(200, split([section("1", "Pets")])),
  });
  show();
  const splits = async () => (await sentTo(calls, SPLIT_PATH)).length;
  const another = async (text: string) => {
    await userEvent.click(
      screen.getByRole("button", { name: "Back to the text" }),
    );
    fireEvent.change(screen.getByLabelText("Text"), {
      target: { value: text },
    });
    await userEvent.click(
      screen.getByRole("button", { name: "Show the sections" }),
    );
  };
  await fillIn();
  await screen.findByLabelText("Heading");
  await another(`${TEXT}!`);
  await screen.findByLabelText("Heading");
  expect(await splits()).toBe(2);

  fireEvent.change(headingField(), { target: { value: "All pets" } });
  await another(TEXT);
  expect((await screen.findByRole("alert")).textContent).toContain(LOSES);
  expect(await splits()).toBe(2);
  await userEvent.click(
    screen.getByRole("button", { name: "Leave it as it is" }),
  );
  expect(screen.queryByText(LOSES)).toBeNull();
  // The text it was split from still leads to what was made of it.
  fireEvent.change(screen.getByLabelText("Text"), {
    target: { value: `${TEXT}!` },
  });
  await userEvent.click(
    screen.getByRole("button", { name: "Show the sections" }),
  );
  expect(headingField().value).toBe("All pets");
  await another(TEXT);
  await userEvent.click(screen.getByRole("button", { name: "Split it again" }));
  await waitFor(() => expect(headingField().value).toBe("Pets"));
  expect(await splits()).toBe(3);
});

// protects=the questions are asked again only once a person said that their changes may go;
// fails_when=**Answer the questions again** drops them unasked;
// no_claim=requests are stubbed.
test("asking the questions again asks first where something was changed", async () => {
  const answers = [
    split([section("1", "Pets")], {
      question: { kind: "contents", until_line: 4 },
    }),
    split([section("1", "Pets")]),
  ];
  const { calls } = server({
    [`POST ${SPLIT_PATH}`]: () =>
      json(200, answers.length > 1 ? answers.shift() : answers[0]),
  });
  show();
  await fillIn();
  await userEvent.click(await screen.findByRole("button", { name: "Yes" }));
  const again = await screen.findByRole("button", {
    name: "Answer the questions again",
  });
  fireEvent.change(headingField(), { target: { value: "All pets" } });
  await userEvent.click(again);
  expect(screen.getByRole("alert").textContent).toContain(LOSES);
  expect(headingField().value).toBe("All pets");
  expect(await sentTo(calls, SPLIT_PATH)).toHaveLength(2);
});

// protects=a person who leaves the page with a pasted text is told where it stands: the browser is asked to warn, and a link to another page of the product asks, while a link to a document of this page keeps the text;
// fails_when=no warning stands while a text is held, one stands with none, a link leaves though the person said no, or a document opened beside the form drops the text;
// no_claim=the browser's own warning is its own, and its Back within the product is not caught.
test("leaving while a text is held is asked about", async () => {
  server();
  const confirm = vi.fn(() => false);
  vi.stubGlobal("confirm", confirm);
  const leaves = () => {
    const event = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(event);
    return !event.defaultPrevented;
  };
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  renderAt(
    `${PAGE}?add=document`,
    <>
      <Link to="/work">Work</Link>
      <Routes>
        <Route
          path="/associations/:associationId/documents"
          element={<Documents />}
        />
        <Route
          path="/associations/:associationId/documents/:documentId"
          element={<Documents />}
        />
        <Route path="/work" element={<p>What waits</p>} />
      </Routes>
      <Address />
    </>,
  );
  const text = await screen.findByLabelText("Text");
  expect(leaves()).toBe(true);
  fireEvent.change(text, { target: { value: TEXT } });
  expect(leaves()).toBe(false);

  await userEvent.click(screen.getByRole("link", { name: RULES.title }));
  expect(confirm).not.toHaveBeenCalled();
  await userEvent.click(
    await screen.findByRole("button", { name: "Add a document" }),
  );
  expect(screen.getByLabelText<HTMLTextAreaElement>("Text").value).toBe(TEXT);

  await userEvent.click(screen.getByRole("link", { name: "Work" }));
  expect(confirm).toHaveBeenCalledWith(
    "The document you began is not saved. This tab keeps it only until you sign out, reload or close it. Go on?",
  );
  expect(screen.queryByText("What waits")).toBeNull();
  expect(screen.getByLabelText<HTMLTextAreaElement>("Text").value).toBe(TEXT);
  confirm.mockReturnValue(true);
  await userEvent.click(screen.getByRole("link", { name: "Work" }));
  expect(await screen.findByText("What waits")).toBeTruthy();
  // The text is still held, so a reload is still warned of.
  expect(leaves()).toBe(false);
  letAllGo();
  expect(leaves()).toBe(true);
});

// protects=a section that arrives with no heading can be saved by a person who writes one or says that there is none, its text is kept whole, and the page says plainly why saving waits;
// fails_when=the reason is not said, no way out stands beside it, the text is changed by either way, or an empty heading is sent;
// no_claim=when the server gives no heading is its own test.
test("a section with no heading waits for one, or for a person to say it has none", async () => {
  const body = `${"The Association keeps the roofs in good repair ".repeat(4)}always.`;
  for (const [way, heading] of [
    ["writes", "Roofs"],
    ["says none", "No heading"],
  ] as const) {
    cleanup();
    queryClient.clear();
    const { calls } = server({
      [`POST ${SPLIT_PATH}`]: () =>
        json(200, split([section("1", "Pets"), section("2", "", { body })])),
      [`POST ${SAVE_PATH}`]: () => executed({ document_id: NEW_ID }),
    });
    show();
    await fillIn();
    expect(
      await screen.findByText(
        "Section 2 has no heading. Write one above, or say that it has none.",
      ),
    ).toBeTruthy();
    expect(
      screen.getByText("1 section above needs you before this can be saved."),
    ).toBeTruthy();
    expect(save().disabled).toBe(true);
    if (way === "writes") {
      const field = screen.getAllByLabelText("Heading")[1] as HTMLElement;
      await userEvent.type(field, heading);
    } else {
      await userEvent.click(
        screen.getByRole("button", {
          name: 'It has none: save it as "No heading"',
        }),
      );
      // The keyboard stays at the section.
      expect(document.activeElement?.textContent).toContain(body.trim());
    }
    expect(screen.queryByText(/has no heading/)).toBeNull();
    expect(screen.queryByText(/needs you before/)).toBeNull();
    await userEvent.click(save());
    await waitFor(async () =>
      expect(await sentTo(calls, SAVE_PATH)).toHaveLength(1),
    );
    expect((await sentTo(calls, SAVE_PATH))[0]).toMatchObject({
      payload: { sections: [{ number: "1" }, { number: "2", heading, body }] },
    });
  }
});

// protects=every number that stands twice is asked about in turn, with each answer sent beside the ones before, and what is said of a line with no heading is how it begins;
// fails_when=a second question of the kind takes the first's answer away, or saving is possible between the two;
// no_claim=which numbers are asked about is the server's.
test("one number after another that stands twice is asked about", async () => {
  const twice = (number: string, line: number, later: string) =>
    split([section(number, "One")], {
      question: {
        kind: "twice",
        number,
        first_line: line,
        first_heading: "The Board may waive it",
        later_line: line + 10,
        later_heading: later,
      },
    });
  const answers = [
    twice("4.2", 5, "Late Fees"),
    twice("6", 9, "The Association keeps the roofs and the walls"),
    split([section("6", "One")]),
  ];
  const { calls } = server({
    [`POST ${SPLIT_PATH}`]: () => json(200, answers.shift()),
  });
  show();
  await fillIn();
  await screen.findByText(
    /^Section 4\.2 stands twice: The Board may waive it,/,
  );
  await userEvent.click(
    screen.getByRole("button", { name: "Late Fees, line 15" }),
  );
  await screen.findByText(
    "Section 6 stands twice: The Board may waive it, and The Association keeps the roofs and the walls. Which is the section?",
  );
  expect(save().disabled).toBe(true);
  await userEvent.click(
    screen.getByRole("button", { name: "The Board may waive it, line 9" }),
  );
  await waitFor(() => expect(save().disabled).toBe(false));
  expect((await sentTo(calls, SPLIT_PATH)).at(-1)).toMatchObject({
    twice: [
      { first_line: 5, line: 15 },
      { first_line: 9, line: 9 },
    ],
  });
});

const NOT_KNOWN = /^The result is not known\. Press Save the document again/;

// protects=an answer of a gateway leaves open whether the document was saved, so the form stays locked and the same call goes out again, while the server's own failure, which stores nothing, lets the form be changed;
// fails_when=a 502 or a 504 with no code lets the title be changed, which would save a second document for good, the second press has another key, or a coded failure locks the form;
// no_claim=that the server's coded failure stores nothing is the server's own test.
test("a gateway's error is a result that is not known", async () => {
  for (const [answer, locked] of [
    [() => new Response("<html>Bad gateway</html>", { status: 502 }), true],
    [() => json(504, {}), true],
    [() => refusal(500, "internal"), false],
  ] as const) {
    cleanup();
    queryClient.clear();
    letAllGo();
    const { calls } = server({
      [`POST ${SPLIT_PATH}`]: () => json(200, split([section("1", "Pets")])),
      [`POST ${SAVE_PATH}`]: answer,
    });
    show();
    await fillIn();
    await screen.findByLabelText("Heading");
    await userEvent.click(save());
    const alert = await screen.findByRole("alert");
    expect(NOT_KNOWN.test(alert.textContent ?? "")).toBe(locked);
    expect(
      screen.getByRole<HTMLButtonElement>("button", {
        name: "Back to the text",
      }).disabled,
    ).toBe(locked);
    await userEvent.click(save());
    await waitFor(async () =>
      expect(await sentTo(calls, SAVE_PATH)).toHaveLength(2),
    );
    const sent = (await sentTo(calls, SAVE_PATH)) as {
      idempotency_key: string;
    }[];
    expect(sent[1]?.idempotency_key).toBe(sent[0]?.idempotency_key);
  }
});

// protects=leaving the page by the browser's Back and coming back loses nothing of a document that is not saved, and it is held for one person and one association in memory alone;
// fails_when=the text, a heading that was changed or the step is gone, another person or another association is shown it, or any of it is in the browser's storage;
// no_claim=a reload loses it, which the browser warns of.
test("a draft outlives its page, for its own person and association", async () => {
  server({
    [`POST ${SPLIT_PATH}`]: () => json(200, split([section("1", "Pets")])),
  });
  const first = show();
  await fillIn();
  await screen.findByLabelText("Heading");
  fireEvent.change(headingField(), { target: { value: "All pets" } });
  first.unmount();
  const stored = JSON.stringify([
    { ...window.localStorage },
    { ...window.sessionStorage },
  ]);
  expect(stored).not.toContain("All pets");
  expect(stored).not.toContain("Put it out");

  const back = show();
  // The page says that one is kept, and opens where the person was.
  await screen.findByText(/^The document you began is not saved\./);
  await userEvent.click(
    await screen.findByRole("button", { name: "Add a document" }),
  );
  expect(headingField().value).toBe("All pets");
  back.unmount();

  queryClient.clear();
  show({ ...ADMIN, id: "01960000-0000-7000-8000-0000000000b2" });
  await userEvent.click(
    await screen.findByRole("button", { name: "Add a document" }),
  );
  expect(screen.getByLabelText<HTMLTextAreaElement>("Text").value).toBe("");
  expect(document.body.textContent).not.toContain("All pets");
  expect(
    heldOf({ userId: ADMIN.id, associationId: "another association" }).text,
  ).toBe("");
});

// protects=an answer that comes after the person left the page is kept with the draft: a saved document's draft is gone and moves nobody, and one with no answer is still locked under its key;
// fails_when=coming back shows a saved document as one to save again, the person is led away from another page, or an unknown result can be changed;
// no_claim=requests are stubbed.
test("an answer that comes after the page was left finds its draft", async () => {
  for (const known of [true, false]) {
    cleanup();
    queryClient.clear();
    letAllGo();
    let answer: (response: Response | PromiseLike<Response>) => void = () => {};
    const { calls } = server({
      [`POST ${SPLIT_PATH}`]: () => json(200, split([section("1", "Pets")])),
      [`POST ${SAVE_PATH}`]: () =>
        new Promise<Response>((resolve) => {
          answer = resolve;
        }),
    });
    const page = show();
    await fillIn();
    await screen.findByLabelText("Heading");
    await userEvent.click(save());
    await waitFor(async () =>
      expect(await sentTo(calls, SAVE_PATH)).toHaveLength(1),
    );
    page.unmount();
    show();
    const opener = await screen.findByRole("button", {
      name: "Add a document",
    });
    await userEvent.click(opener);
    // Still out: it cannot be sent twice.
    expect(save().disabled).toBe(true);
    answer(known ? executed({ document_id: NEW_ID }) : json(504, {}));
    if (known) {
      await waitFor(() =>
        expect(screen.getByLabelText<HTMLTextAreaElement>("Text").value).toBe(
          "",
        ),
      );
      expect(screen.getByTestId("address").textContent).toBe(
        `${PAGE}?add=document`,
      );
    } else {
      await screen.findByText(NOT_KNOWN);
      expect(
        document.querySelector<HTMLFieldSetElement>("fieldset")?.disabled,
      ).toBe(true);
      expect(save().disabled).toBe(false);
    }
  }
});

// protects=a person can always learn what became of a press with no answer: Close reads the list first and says whether the document is on it and what to do, and then closes;
// fails_when=Close hides the locked form with no word, says what the list does not hold, or never closes;
// no_claim=requests are stubbed.
test("Close on a form with no answer reads the list and says what to do", async () => {
  const items: unknown[] = [RULES];
  let up = true;
  server({
    [`GET ${UNDER}/documents`]: () =>
      up ? json(200, { items, next_cursor: null }) : json(500, {}),
    [`POST ${SPLIT_PATH}`]: () => json(200, split([section("1", "Pets")])),
    [`POST ${SAVE_PATH}`]: () => noAnswer(),
  });
  show();
  await fillIn();
  await screen.findByLabelText("Heading");
  await userEvent.click(save());
  await screen.findByText(NOT_KNOWN);
  const close = () =>
    userEvent.click(screen.getByRole("button", { name: "Close" }));
  up = false;
  await close();
  await screen.findByText(/the list of documents could not be read\./);
  up = true;
  await close();
  await screen.findByText(
    '"House Rules" is not on the list of documents yet. Press Save the document again to finish: it is not saved twice. Close hides this form and keeps it.',
  );
  await close();
  expect(document.querySelector(".add-document")).toBeNull();

  await userEvent.click(screen.getByRole("button", { name: "Add a document" }));
  await userEvent.click(save());
  await screen.findByText(NOT_KNOWN);
  items.push({ ...RULES, id: NEW_ID, title: "House Rules" });
  await close();
  await screen.findByText(/^"House Rules" is on the list of documents\. Press/);
});

// protects=many sections with no heading take one press, which names how many there are and leaves the others as they are;
// fails_when=the count is wrong, a heading that stands is changed, the button stands for one section or for none, or it asks something more;
// no_claim=none.
test("one press says that every section left has no heading", async () => {
  server({
    [`POST ${SPLIT_PATH}`]: () =>
      json(
        200,
        split([
          section("1", "Pets"),
          section("2", "", { body: "Two." }),
          section("3", "", { body: "Three." }),
          section("4", "", { body: "Four." }),
        ]),
      ),
  });
  show();
  await fillIn();
  const headings = () =>
    screen
      .getAllByLabelText<HTMLInputElement>("Heading")
      .map((one) => one.value);
  await waitFor(() => expect(headings()).toHaveLength(4));
  const all = /sections have no heading: save each as "No heading"$/;
  expect(screen.getByRole("button", { name: all }).textContent).toMatch(/^3 /);
  fireEvent.change(screen.getAllByLabelText("Heading")[1] as HTMLElement, {
    target: { value: "Trash" },
  });
  await userEvent.click(
    screen.getByRole("button", {
      name: '2 sections have no heading: save each as "No heading"',
    }),
  );
  expect(headings()).toEqual(["Pets", "Trash", "No heading", "No heading"]);
  expect(screen.queryByRole("button", { name: all })).toBeNull();
  expect(save().disabled).toBe(false);
  // One alone has its own button.
  fireEvent.change(screen.getAllByLabelText("Heading")[2] as HTMLElement, {
    target: { value: "" },
  });
  expect(screen.queryByRole("button", { name: all })).toBeNull();
});

// protects=Sign out asks the same question as the links while a document is held, and lets every draft go, so that the next person in this tab is shown none;
// fails_when=Sign out loses the text unasked, goes on after a no, asks where nothing is held, or leaves the draft behind;
// no_claim=requests are stubbed.
test("Sign out asks first while a draft is held, and lets it go", async () => {
  const owner = { userId: ADMIN.id, associationId: "one" };
  const confirm = vi.fn(() => false);
  vi.stubGlobal("confirm", confirm);
  const { seen } = stubFetch({
    "GET /api/work/associations": () => json(200, { items: [] }),
    "GET /api/work/waiting": () => json(404, {}),
    "POST /api/auth/logout": () => new Response(null, { status: 204 }),
  });
  const press = async () =>
    userEvent.click(await screen.findByRole("button", { name: "Sign out" }));
  const out = () =>
    seen().filter((one) => one === "POST /api/auth/logout").length;
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const app = renderAt("/associations", <App />);
  change(owner, heldOf(owner).form, { text: TEXT });
  await press();
  expect(confirm).toHaveBeenCalledWith(
    "The document you began is not saved. This tab keeps it only until you sign out, reload or close it. Go on?",
  );
  expect(out()).toBe(0);
  expect(heldOf(owner).text).toBe(TEXT);

  confirm.mockReturnValue(true);
  await press();
  await screen.findByRole("heading", { name: "Sign in" });
  expect(heldOf(owner).text).toBe("");
  app.unmount();

  confirm.mockClear();
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  renderAt("/associations", <App />);
  await press();
  await screen.findByRole("heading", { name: "Sign in" });
  expect(confirm).not.toHaveBeenCalled();
  expect(out()).toBe(2);
});

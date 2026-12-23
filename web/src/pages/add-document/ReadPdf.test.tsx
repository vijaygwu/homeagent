// A PDF in the form that adds a document, and the lines of a text that look
// like titles (docs/specs/m5-2-a-pdf-that-holds-text.md, test 13). Every name
// and text here is made up, and no PDF is read: the server's answer is
// stubbed.
import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import type { Pdf, PdfPage, Split, SplitSection } from "../../api/onboarding";
import { SESSION_KEY } from "../../session";
import { ADMIN, json, renderAt, stubFetch } from "../../test/helpers";
import { Documents } from "../Documents";
import { executed } from "../owner-emails/support";
import { letAllGo } from "./drafts";
import { MOST_FILE_BYTES } from "./pdf";

const UNDER = "/api/associations/01960000-0000-7000-8000-0000000000a1";
const PAGE = "/associations/01960000-0000-7000-8000-0000000000a1/documents";
const PDF_PATH = `${UNDER}/document-pdf`;
const SPLIT_PATH = `${UNDER}/document-sections`;
const SAVE_PATH = "/api/commands/record_document";
const NEW_ID = "01960000-0000-7000-8000-0000000000d9";
const MARKUP = "<img src=x onerror=alert(1)>";
const LOOKED = /^I looked at these pages/;

type Stubs = Parameters<typeof stubFetch>[0];

function page(
  number: number,
  lines: string[],
  given: Partial<PdfPage> = {},
): PdfPage {
  return {
    page: number,
    lines: lines.map((text) => ({
      text: text.replace(/^~/, ""),
      // A line that begins with "~" is one that repeats.
      repeated: text.startsWith("~"),
    })),
    state: "read",
    doubts: [],
    has_picture: false,
    raised: [],
    ...given,
  };
}

const POND: Pdf = {
  pages: [
    page(1, ["~Pond rules, page 1", "1. Boats", `A boat ${MARKUP} is green.`]),
    page(2, ["~Pond rules, page 2", "Use of the Pond", "Each assess-"]),
    page(3, ["~Pond rules, page 3", "ment is due.", "2. Ducks", "One each."], {
      state: "little",
    }),
  ],
  hyphens: [
    {
      page: 2,
      line: 3,
      joined: "assessment",
      kept: "assess-ment",
      suggested: null,
    },
  ],
  repaired: false,
  attachments: false,
};

function section(
  number: string,
  heading: string,
  body: string,
  line: number,
  titles: number[] = [],
): SplitSection {
  return {
    number,
    heading,
    body,
    line,
    missing: [],
    article: null,
    numbers_in_text: [],
    titles_in_text: titles,
    amends: null,
  };
}

function show(routes: Stubs = {}) {
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const fetch = stubFetch({
    [`GET ${UNDER}/documents`]: () =>
      json(200, { items: [], next_cursor: null }),
    [`GET ${UNDER}/document-entry`]: () => json(200, { open: true }),
    [`GET /api/documents/${NEW_ID}`]: () => json(404, {}),
    [`POST ${PDF_PATH}`]: () => json(200, POND),
    ...routes,
  });
  renderAt(
    PAGE,
    <Routes>
      <Route
        path="/associations/:associationId/documents"
        element={<Documents />}
      />
      <Route
        path="/associations/:associationId/documents/:documentId"
        element={<Documents />}
      />
    </Routes>,
  );
  return fetch;
}

async function openForm() {
  await userEvent.click(
    await screen.findByRole("button", { name: "Add a document" }),
  );
  fireEvent.change(screen.getByLabelText("Kind"), {
    target: { value: "rules" },
  });
  fireEvent.change(screen.getByLabelText("Title"), {
    target: { value: "Pond Rules" },
  });
  fireEvent.change(screen.getByLabelText("Date it takes effect"), {
    target: { value: "2026-01-01" },
  });
}

function choose(size = 9, type = "application/pdf") {
  const file = new File(["%PDF-1.7\n"], "Secret name.pdf", { type });
  Object.defineProperty(file, "size", { value: size });
  fireEvent.change(screen.getByLabelText("The PDF"), {
    target: { files: [file] },
  });
}

const button = (name: string | RegExp) => screen.getByRole("button", { name });
const press = (name: string | RegExp) => userEvent.click(button(name));
const textBox = () => screen.getByLabelText("Text") as HTMLTextAreaElement;

afterEach(() => {
  cleanup();
  letAllGo();
  queryClient.clear();
});

// protects=the person sees how many pages were read, each to look at, and each page's text, before any of it is used; what repeats is left out unless they say so, a broken word is as they say, and markup stays text;
// fails_when=the text goes into the box before the person says that they looked, a page is not named, a choice does nothing, a tag becomes an element, or the file's name is shown or sent;
// no_claim=how the browser opens its own choice of a file is not looked at.
test("a PDF is shown page by page, and its text is used once the person says that they looked", async () => {
  const { calls } = show();
  await openForm();
  choose();
  await screen.findByText(/^3 pages were read\. Compare this number/);
  const [sent] = calls.filter((request) =>
    request.url.endsWith("/document-pdf"),
  );
  expect(sent?.headers.get("Content-Type")).toBe("application/pdf");
  expect(await sent?.text()).toBe("%PDF-1.7\n");
  expect(JSON.stringify([...(sent?.headers ?? [])])).not.toContain("Secret");
  expect(document.body.textContent).not.toContain("Secret name");
  screen.getByText(/^The PDF is not kept\./);
  screen.getByText("Page 3 gave little: 25 letters.");

  // Every page is there, the one to look at first.
  await press("The other 2 pages");
  const pages = screen
    .getAllByRole("button", { name: /^Page \d: / })
    .map((one) => one.textContent);
  expect(pages).toEqual([
    "Page 3: 25 letters",
    "Page 1: 46 letters",
    "Page 2: 23 letters",
  ]);
  await press(/^Page 1: /);
  screen.getByText(/A boat <img src=x onerror=alert\(1\)> is green\./);
  expect(document.querySelector("img")).toBeNull();

  // Every line that goes is shown as it stands, and is marked in its page.
  screen.getByText(/^These lines stand on 3 of 3 pages/);
  for (const page of [1, 2, 3]) {
    screen.getByText(`Page ${page}: "Pond rules, page ${page}"`);
  }
  expect(document.body.textContent).not.toContain("#");
  const opened = document.querySelector(".add-document-text");
  expect(opened?.textContent).toBe(
    `Pond rules, page 1 left out\n1. Boats\nA boat ${MARKUP} is green.\n`,
  );
  const leaveOut = screen.getByLabelText(/^Leave them out/) as HTMLInputElement;
  expect(leaveOut.checked).toBe(true);
  await userEvent.click(leaveOut);
  expect(opened?.textContent).not.toContain("left out");
  await userEvent.click(leaveOut);
  await press("1 word is broken at a line's end");
  expect(button("Leave it broken").getAttribute("aria-pressed")).toBe("true");
  await press("Join: assessment");
  expect(button("Join: assessment").getAttribute("aria-pressed")).toBe("true");

  const use = button("Use this text") as HTMLButtonElement;
  expect(use.disabled).toBe(true);
  await userEvent.click(screen.getByLabelText(LOOKED));
  await userEvent.click(use);
  expect(textBox().value).toBe(
    `1. Boats\nA boat ${MARKUP} is green.\nUse of the Pond\nEach assessment\nis due.\n2. Ducks\nOne each.`,
  );
  expect(screen.queryByText(/^3 pages were read/)).toBeNull();
});

// protects=a text that stands in the box is not lost to a PDF unasked;
// fails_when=it is replaced without a question, or goes where the person leaves it as it is;
// no_claim=none.
test("a text in the box goes only where the person says so", async () => {
  show();
  await openForm();
  fireEvent.change(textBox(), { target: { value: "My own words." } });
  choose();
  await userEvent.click(await screen.findByLabelText(LOOKED));
  await userEvent.click(screen.getByLabelText(/^Leave them out/));
  await press("Use this text");
  expect(textBox().value).toBe("My own words.");
  await press("Leave it as it is");
  expect(textBox().value).toBe("My own words.");
  await press("Use this text");
  await press("Put it in the box");
  // The person kept the lines that repeat.
  expect(textBox().value).toMatch(/^Pond rules, page 1\n1\. Boats\n/);
});

// protects=what a person was told to look at stands above the box while they type in what is missing, and goes once the text is split;
// fails_when=it goes with the list of the pages, or stays above a text that was split;
// no_claim=whether what was typed in is right.
test("the pages to look at stay above the box until the text is split", async () => {
  show({ [`POST ${SPLIT_PATH}`]: () => json(200, TITLED.split) });
  await openForm();
  choose();
  await userEvent.click(await screen.findByLabelText(LOOKED));
  await press("Use this text");
  expect(screen.queryByText(/^3 pages were read/)).toBeNull();
  screen.getByText(/^Look at these in the PDF, and type in below/);
  const named = screen.getByText("Page 3 gave little: 25 letters.");
  expect(
    named.compareDocumentPosition(textBox()) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  fireEvent.change(textBox(), { target: { value: TITLED.text } });
  screen.getByText("Page 3 gave little: 25 letters.");
  await press("Show the sections");
  await press("Back to the text");
  expect(screen.queryByText("Page 3 gave little: 25 letters.")).toBeNull();
});

// protects=what was said of a PDF's pages is not said of another text that is pasted in the place of the PDF's;
// fails_when=it stays above that text, or goes where only a part is pasted in, as what was missing is, or the same text is pasted back;
// no_claim=a text that is typed anew by hand keeps it until it is split.
test("another text in the box takes the pages to look at away", async () => {
  show();
  await openForm();
  choose();
  await userEvent.click(await screen.findByLabelText(LOOKED));
  await press("Use this text");
  const named = () => screen.queryByText("Page 3 gave little: 25 letters.");
  const whole = textBox().value;
  const paste = (text: string) =>
    fireEvent.paste(textBox(), { clipboardData: { getData: () => text } });
  textBox().setSelectionRange(3, 3);
  paste("What was missing.");
  expect(named()).not.toBeNull();
  fireEvent.change(textBox(), { target: { value: "" } });
  paste(whole);
  expect(named()).not.toBeNull();
  paste("1. Lamps\nAnother text.");
  expect(named()).toBeNull();
});

// protects=every reading says what no text can hold: an amount that is a small picture, or is drawn as lines, has no mark of its own;
// fails_when=a page that reads well says nothing of it;
// no_claim=no page is named for it.
test("each reading says that a picture's words are not in the text", async () => {
  show();
  await openForm();
  choose();
  expect((await screen.findByText(/^3 pages were read/)).textContent).toContain(
    "Words that are a picture or are drawn as lines are not in this text.",
  );
});

// protects=after a reading was stopped the server can still be at it, and the next try says so;
// fails_when=the person is told of another PDF alone, and knows of none;
// no_claim=how long it takes.
test("a try after a stopped reading says why the reader is busy", async () => {
  show({
    [`POST ${PDF_PATH}`]: () =>
      json(503, { detail: "pdf_reader_busy", number: null }),
  });
  await openForm();
  choose();
  expect((await screen.findByRole("alert")).textContent).toContain(
    "If you stopped a reading, the server can take half a minute to end it.",
  );
});

// protects=what was read of one PDF, and what the person said of it, stays while another is read, and is replaced only by one that was read; and the keyboard goes to what came of it;
// fails_when=a second file that is refused leaves nothing, or an answer comes in silence;
// no_claim=what a screen reader says of it was not heard.
test("a second PDF takes the place of the first only once it was read", async () => {
  let answer = () => json(200, POND);
  show({ [`POST ${PDF_PATH}`]: () => answer() });
  await openForm();
  choose();
  const first = await screen.findByText(/^3 pages were read/);
  await waitFor(() => expect(document.activeElement).toBe(first));
  await userEvent.click(screen.getByLabelText(LOOKED));

  answer = () => json(422, { detail: "pdf_protected", number: null });
  choose();
  const said = await screen.findByRole("alert");
  expect(said.textContent).toMatch(
    /^This PDF is protected\..* What was read before is still below\.$/,
  );
  expect(document.activeElement).toBe(button("Choose a PDF"));
  screen.getByText(/^3 pages were read/);
  expect((screen.getByLabelText(LOOKED) as HTMLInputElement).checked).toBe(
    true,
  );

  answer = () =>
    json(200, { ...POND, pages: POND.pages.slice(0, 1), hyphens: [] });
  choose();
  const second = await screen.findByText(/^1 page was read/);
  await waitFor(() => expect(document.activeElement).toBe(second));
  expect(screen.queryByRole("alert")).toBeNull();
  expect((screen.getByLabelText(LOOKED) as HTMLInputElement).checked).toBe(
    false,
  );
  // No line of so short a file is proposed to be left out.
  screen.getByText(/^A PDF of one or two pages keeps its headers/);
});

// protects=a reading that takes too long can be stopped, and the form is as it was;
// fails_when=there is no way out but to wait, or the answer that comes later is taken;
// no_claim=the server goes on with what it began, for 25 seconds at most.
test("a reading can be stopped", async () => {
  let stopped = false;
  show({
    [`POST ${PDF_PATH}`]: (request) =>
      new Promise<Response>((_, reject) => {
        request.signal.addEventListener("abort", () => {
          stopped = true;
          reject(new DOMException("stopped", "AbortError"));
        });
      }),
  });
  await openForm();
  choose();
  await press("Stop reading");
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The reading was stopped.",
  );
  expect(stopped).toBe(true);
  expect(screen.queryByRole("button", { name: "Stop reading" })).toBeNull();
  expect((button("Choose a PDF") as HTMLButtonElement).disabled).toBe(false);
});

// protects=many lines that go are each shown as they stand, by one press;
// fails_when=only a pattern of them is shown;
// no_claim=none.
test("more than 20 lines that repeat open in place", async () => {
  const pages = Array.from({ length: 21 }, (_, at) =>
    page(at + 1, [`~Page ${at + 1} of 21`, "Words."]),
  );
  show({
    [`POST ${PDF_PATH}`]: () => json(200, { ...POND, pages, hyphens: [] }),
  });
  await openForm();
  choose();
  await userEvent.click(
    await screen.findByRole("button", {
      name: 'All 21 lines, from "Page 1 of 21" to "Page 21 of 21"',
    }),
  );
  const lines = screen.getAllByRole("listitem").map((one) => one.textContent);
  expect(lines).toHaveLength(21);
  expect(lines[11]).toBe('Page 12: "Page 12 of 21"');
});

// protects=a line that may go on from the one above it is asked about with both lines, and the answer is what is sent;
// fails_when="5 Business Days" is a section and nothing is asked, or the answer is another;
// no_claim=which lines are asked about is the server's.
test("a line that may go on from the one above is asked about", async () => {
  const asked: unknown[] = [];
  show({
    [`POST ${SPLIT_PATH}`]: async (request) => {
      const { wrapped } = (await request.json()) as { wrapped: unknown[] };
      asked.push(wrapped);
      return json(200, {
        ...TITLED.split,
        question:
          asked.length > 1
            ? null
            : {
                kind: "wrapped",
                number: "5",
                line: 3,
                heading: "Business Days of the notice",
                above: "The Board must answer within",
              },
      });
    },
  });
  await toSections();
  const question = await screen.findByRole("region", { name: "A question" });
  expect(question.textContent).toContain(
    'Line 3 begins with 5: "Business Days of the notice". The line above it ends no sentence: "The Board must answer within".',
  );
  expect(save().disabled).toBe(true);
  await press("No, it goes on from the line above");
  await waitFor(() =>
    expect(asked).toEqual([[], [{ line: 3, begins: false }]]),
  );
  await screen.findByRole("button", { name: "Answer the questions again" });
});

// protects=one press answers every line that waits for the same question, and each of them is shown, with the line above it, before the press;
// fails_when=a line is answered that was not shown, the press stands above one, or an answer is sent that nobody pressed;
// no_claim=which lines wait is the server's.
test("one press says that each of the rest begins a section", async () => {
  const asked: unknown[] = [];
  const line = (at: number) => ({
    number: `${at}`,
    line: at,
    heading: `Rule ${at}`,
    above: `Each boat on the ${at}`,
  });
  show({
    [`POST ${SPLIT_PATH}`]: async (request) => {
      asked.push(((await request.json()) as { wrapped: unknown }).wrapped);
      const question =
        asked.length > 1
          ? null
          : { kind: "wrapped", ...line(2), rest: [line(3), line(4)] };
      return json(200, { ...TITLED.split, question });
    },
  });
  await toSections();
  const each = await screen.findByRole("button", {
    name: "Each of the rest begins a section, this one too",
  });
  expect(asked).toEqual([[]]);
  for (const words of [
    'Line 3 begins with 3: "Rule 3". Above it: "Each boat on the 3"',
    'Line 4 begins with 4: "Rule 4". Above it: "Each boat on the 4"',
  ]) {
    expect(
      screen.getByText(words).compareDocumentPosition(each) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  }
  await userEvent.click(each);
  await waitFor(() =>
    expect(asked[1]).toEqual(
      [2, 3, 4].map((at) => ({ line: at, begins: true })),
    ),
  );
});

// protects=of a text with more lines that wait than are given, the page says how many more there are, and offers no press for lines that nobody saw;
// fails_when=the rest go unsaid, or one press answers for them;
// no_claim=how many are given is the server's.
test("lines that wait and are not listed are counted", async () => {
  const line = (at: number) => ({
    number: `${at}`,
    line: at,
    heading: `Rule ${at}`,
    above: "Each boat on the",
  });
  const question = {
    kind: "wrapped" as const,
    ...line(2),
    rest: [line(3)],
    rest_count: 5,
  };
  show({
    [`POST ${SPLIT_PATH}`]: () => json(200, { ...TITLED.split, question }),
  });
  await toSections();
  await screen.findByText("4 more lines wait and are not listed.");
  screen.getByText(/^Too many lines are waiting to be answered here\./);
  screen.getByText(/^Line 3 begins with 3/);
  expect(
    screen.queryByRole("button", { name: /^Each of the rest/ }),
  ).toBeNull();
});

// protects=where no press can answer all the lines that wait, the page says so and what to do, at the first line too many;
// fails_when=the press goes away in silence, is offered for more answers than the server takes, or 200 are called too many;
// no_claim=none.
test.each([
  [200, false],
  [201, true],
])(
  "of %i lines that wait it is said whether they are too many",
  async (count, isTooMany) => {
    const lines = Array.from({ length: count }, (_, at) => ({
      number: `${at + 2}`,
      line: at + 2,
      heading: "Rule",
      above: "Each boat on the",
    }));
    const [first, ...rest] = lines;
    const question = {
      kind: "wrapped",
      ...first,
      rest,
      rest_count: rest.length,
    };
    show({
      [`POST ${SPLIT_PATH}`]: () => json(200, { ...TITLED.split, question }),
    });
    await toSections();
    await screen.findByRole("region", { name: "A question" });
    const said = screen.queryByText(
      "Too many lines are waiting to be answered here. Go back and add the document in parts.",
    );
    const each = screen.queryByRole("button", { name: /^Each of the rest/ });
    expect([said !== null, each === null]).toEqual([isTooMany, isTooMany]);
  },
);

// protects=each refusal says why in plain words, and what the person can do;
// fails_when=a code has no words of its own, or a part of a text is shown;
// no_claim=which file is refused is the server's tests'.
test.each([
  [422, "not_a_pdf", null, "This file is not a PDF."],
  [415, "not_sent_as_a_pdf", null, "This file is not a PDF."],
  [422, "pdf_is_a_scan", null, "This PDF is a picture of its pages"],
  [422, "pdf_has_no_text", null, "No text was found in this PDF."],
  [422, "pdf_protected", null, "This PDF is protected."],
  [422, "pdf_broken", null, "This PDF is damaged and cannot be opened."],
  [422, "pdf_too_many_pages", 412, "This PDF has 412 pages. At most 300"],
  [422, "pdf_too_much_text", 600_001, "This PDF holds 600001 bytes of text."],
  [422, "pdf_too_slow", null, "This PDF took too long to read"],
  [422, "pdf_too_slow_to_arrive", null, "This PDF took too long to arrive"],
  [422, "pdf_reader_failed", null, "This PDF could not be read"],
  [503, "pdf_reader_busy", null, "Another PDF is being read. Try again"],
  [503, "pdf_reader_unavailable", null, "PDFs cannot be read on this copy."],
  [413, "pdf_too_large", null, "This PDF is too large. At most 20 MB"],
  [403, "document_entry_off", null, "Documents cannot be added on this copy."],
  [403, "forbidden", null, "Your role cannot do this."],
  [502, "", null, "The PDF could not be read. Try again."],
])("a refusal %i %s says why", async (status, detail, number, words) => {
  show({ [`POST ${PDF_PATH}`]: () => json(status, { detail, number }) });
  await openForm();
  choose();
  const said = await screen.findByRole("alert");
  expect(said.textContent).toContain(words);
  expect(screen.queryByRole("button", { name: "Use this text" })).toBeNull();
  expect((button("Choose a PDF") as HTMLButtonElement).disabled).toBe(false);
});

// protects=a file that is too large is not sent, and one whose sending fails can be chosen again;
// fails_when=it is sent, or the form stays closed after a failure;
// no_claim=none.
test("a file that is too large is refused before it is sent", async () => {
  const { calls } = show({
    [`POST ${PDF_PATH}`]: () => Promise.reject(new TypeError("no answer")),
  });
  await openForm();
  choose(MOST_FILE_BYTES + 1);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "This PDF has 20.1 MB. At most 20 MB can be read. Paste its text below.",
  );
  const sent = () =>
    calls.filter(({ url }) => url.endsWith("/document-pdf")).length;
  expect(sent()).toBe(0);
  choose(MOST_FILE_BYTES);
  await screen.findByText("The PDF could not be read. Try again.");
  expect(sent()).toBe(1);
});

const TITLED = {
  text: "1. Boats\nUse of the Pond\nGreen.\nOf Lamps\n2. Ducks\nOne each.\nOf Feed",
  split: {
    sections: [
      section("1", "Boats", "Use of the Pond\nGreen.\nOf Lamps", 1, [2, 4]),
      section("2", "Ducks", "One each.\nOf Feed", 5, [7]),
    ],
    outside: [],
    question: null,
  } satisfies Split,
};

async function toSections(text = TITLED.text) {
  await openForm();
  fireEvent.change(textBox(), { target: { value: text } });
  await press("Show the sections");
}
const asked = (line: string) =>
  screen.queryByRole("region", { name: `"${line}" looks like a title.` });
const save = () => button("Save the document") as HTMLButtonElement;

// protects=decision 4: saving waits until each line that looks like a title, of a pasted text too, has an answer, and each of the three answers does what it says;
// fails_when=the document can be saved before, an answer is offered that cannot be, or what is saved is not what the person made;
// no_claim=which lines are asked about is the server's.
test("saving waits for each line that looks like a title", async () => {
  const saved: unknown[] = [];
  show({
    [`POST ${SPLIT_PATH}`]: () => json(200, TITLED.split),
    [`POST ${SAVE_PATH}`]: async (request) => {
      saved.push(await request.json());
      return executed({ document_id: NEW_ID });
    },
  });
  await toSections();
  await screen.findByText(
    "3 lines look like titles and are still in the text.",
  );
  expect(save().disabled).toBe(true);
  expect(document.querySelectorAll("mark")).toHaveLength(3);
  const choices = (line: string) =>
    within(asked(line) as HTMLElement)
      .getAllByRole("button")
      .map((one) => one.textContent);
  // A line in the middle of a text can stand above nothing.
  expect(choices("Use of the Pond")).toEqual([
    "It begins a section",
    "It is part of the text",
  ]);
  expect(choices("Of Lamps")).toContain("It is a title above the next section");

  const choice = (line: string, name: string) =>
    userEvent.click(
      within(asked(line) as HTMLElement).getByRole("button", { name }),
    );
  await choice("Use of the Pond", "It is part of the text");
  expect(asked("Use of the Pond")).toBeNull();
  await choice("Of Lamps", "It is a title above the next section");
  screen.getByText("8 characters are in no section and will not be saved");
  screen.getByText("1 line looks like a title and is still in the text.");
  expect(save().disabled).toBe(true);

  await choice("Of Feed", "It begins a section");
  expect(
    (screen.getByLabelText("It begins at the line") as HTMLSelectElement)
      .selectedOptions[0]?.textContent,
  ).toBe("Of Feed");
  expect((screen.getByLabelText("Its heading") as HTMLInputElement).value).toBe(
    "Of Feed",
  );
  await press("Cancel");
  await press("The rest are part of the text");
  expect(screen.queryByText(/looks? like (a )?title/)).toBeNull();
  await waitFor(() => expect(save().disabled).toBe(false));
  await userEvent.click(save());
  await waitFor(() => expect(saved).toHaveLength(1));
  expect(saved[0]).toMatchObject({
    payload: {
      sections: [
        { number: "1", body: "Use of the Pond\nGreen." },
        { number: "2", body: "One each.\nOf Feed" },
      ],
    },
  });
});

// protects=one press for all that are left stands below the last line that is asked about, and nothing is asked while a question about the numbers stands;
// fails_when=it stands above a line that the person has not seen, or a line is asked about that the answer will split anew;
// no_claim=none.
test("the press for all that are left stands below the last of them", async () => {
  let question: Split["question"] = { kind: "contents", line: 2 } as never;
  show({
    [`POST ${SPLIT_PATH}`]: () => json(200, { ...TITLED.split, question }),
  });
  await toSections();
  await screen.findByRole("region", { name: "A question" });
  expect(document.querySelector("mark")).toBeNull();
  expect(asked("Of Lamps")).toBeNull();
  question = null;
  await press("No");
  const rest = await screen.findByRole("button", {
    name: "The rest are part of the text",
  });
  for (const mark of document.querySelectorAll("mark")) {
    expect(
      mark.compareDocumentPosition(rest) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  }
});

// protects=a section of a PDF's text says on which page it begins until the text is changed by hand;
// fails_when=the page is another, or one is said of a changed text, where it could be wrong;
// no_claim=the page is the place in the file, whatever number is printed on it.
test("a section says the page of the PDF it begins on until the text is changed", async () => {
  const splitting = vi.fn(async (request: Request) => {
    const { text } = (await request.json()) as { text: string };
    const lines = text.split("\n");
    const at = lines.indexOf("2. Ducks");
    return json(200, {
      sections: [
        section("1", "Boats", lines.slice(1, at).join("\n"), 1),
        section("2", "Ducks", lines.slice(at + 1).join("\n"), at + 1),
      ],
      outside: [],
      question: null,
    });
  });
  show({ [`POST ${SPLIT_PATH}`]: splitting });
  await openForm();
  choose();
  await userEvent.click(await screen.findByLabelText(LOOKED));
  await press("Use this text");
  await press("Show the sections");
  await screen.findByText("Begins on page 1.");
  screen.getByText("Begins on page 3.");
  await press("Back to the text");
  fireEvent.change(textBox(), {
    target: { value: `${textBox().value} More.` },
  });
  await press("Show the sections");
  await waitFor(() => expect(splitting).toHaveBeenCalledTimes(2));
  await screen.findByText(/One each\. More\./);
  expect(screen.queryByText(/^Begins on page/)).toBeNull();
});

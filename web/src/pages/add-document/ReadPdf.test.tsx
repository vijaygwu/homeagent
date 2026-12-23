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

  screen.getByText(
    /"Pond rules, page #" stands on 3 of 3 pages\.\s+Pages 1 to 3\./,
  );
  const leaveOut = screen.getByLabelText(/^Leave it out/) as HTMLInputElement;
  expect(leaveOut.checked).toBe(true);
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
  await userEvent.click(screen.getByLabelText(/^Leave it out/));
  await press("Use this text");
  expect(textBox().value).toBe("My own words.");
  await press("Leave it as it is");
  expect(textBox().value).toBe("My own words.");
  await press("Use this text");
  await press("Put it in the box");
  // The person kept the lines that repeat.
  expect(textBox().value).toMatch(/^Pond rules, page 1\n1\. Boats\n/);
});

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
  [422, "pdf_reader_failed", null, "This PDF could not be read"],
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

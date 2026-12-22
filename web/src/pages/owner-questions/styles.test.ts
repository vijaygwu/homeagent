// The rules of the style sheet for the Owner questions page, and its files,
// read as text (look rules 1, 6, 7 and 13).
import { expect, test } from "vitest";
import answerSource from "./Answer.tsx?raw";
import draftSource from "./Draft.tsx?raw";
import pageSource from "./OwnerQuestions.tsx?raw";
import paneSource from "./QuestionPane.tsx?raw";

type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: { cwd(): string; getBuiltinModule(name: "node:fs"): FileSystem };
};
// Vitest leaves style sheets out of what it imports, so it is read from the
// disk. Vitest runs in `web/`.
const SHEET = node.process
  .getBuiltinModule("node:fs")
  .readFileSync(`${node.process.cwd()}/src/styles.css`, "utf8")
  .replace(/\/\*[\s\S]*?\*\//g, "");

const SOURCES = [answerSource, draftSource, pageSource, paneSource];

/** Each rule that names a class of the page: its selectors and its body. */
const RULES = [...SHEET.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
  .map(([, selectors = "", body = ""]) => ({
    selectors: selectors.split(",").map((one) => one.trim()),
    body,
  }))
  .filter(({ selectors }) =>
    selectors.some((one) => one.includes(".owner-question")),
  );

/** The bodies of the rules of one selector, in the sheet's order. */
function bodies(selector: string): string[] {
  return RULES.filter(({ selectors }) => selectors.includes(selector)).map(
    ({ body }) => body,
  );
}

// protects=look rules 1, 6, 7 and 13: every rule of the page begins with its class, names a class its files write and scrolls nothing; a question's text and a reply keep their line breaks and break anywhere, and a row's text is clipped by the style; a small window has one column with the pane first; and on paper the pane is no card and no form is printed;
// fails_when=a rule reaches another page or names a class no file writes, a text collapses its lines or cannot break, the small window keeps two columns, or paper shows a card, the choices or the form;
// no_claim=the style sheet is read as text: a page's width is a browser file's.
test("the page's rules are its own, keep a text's lines and hold to a small window and to paper", () => {
  expect(RULES.length).toBeGreaterThan(20);
  for (const { selectors, body } of RULES) {
    for (const selector of selectors) {
      expect(selector).toMatch(/^\.owner-questions(?![\w-])/);
      for (const [, name = ""] of selector.matchAll(
        /\.(owner-question-\w+)/g,
      )) {
        expect(
          SOURCES.some((source) => source.includes(`className="${name}"`)),
          name,
        ).toBe(true);
      }
    }
    expect(body).not.toMatch(/overflow(-x|-y)?: (auto|scroll)/);
  }
  for (const text of ["text", "reply"]) {
    const [body] = bodies(`.owner-questions .owner-question-${text}`);
    expect(body, text).toContain("white-space: pre-wrap");
    expect(body, text).toContain("overflow-wrap: anywhere");
  }
  expect(bodies(".owner-questions .owner-question-words")[0]).toContain(
    "-webkit-line-clamp: 2",
  );
  const [screen, small, paper] = bodies(
    ".owner-questions .owner-question-pane",
  );
  expect(screen).toContain("overflow-wrap: anywhere");
  expect(screen).toContain("min-width: 0");
  expect(small).toContain("order: -1");
  expect(paper).toContain("box-shadow: none");
  expect(
    bodies(
      ".owner-questions .owner-question-columns:has(> .owner-question-pane)",
    )[1],
  ).toContain("grid-template-columns: minmax(0, 1fr)");
  for (const hidden of [
    ".owner-questions > .filters",
    ".owner-questions .owner-question-pane .owner-question-back",
    ".owner-questions .owner-question-answer",
    ".owner-questions .owner-question-draft > .form-buttons",
  ]) {
    expect(bodies(hidden).at(-1), hidden).toContain("display: none");
  }
});

// protects=M4-3, "What the staff see": no file of the page sets HTML;
// fails_when=one of the four files that draw writes a way to parse a text as markup;
// no_claim=the sources are read as text; the pane's test draws a text with a tag.
test("no file of the page sets HTML", () => {
  for (const source of SOURCES) {
    expect(source).not.toMatch(
      /dangerouslySetInnerHTML|innerHTML|outerHTML|insertAdjacentHTML|DOMParser/,
    );
  }
});
